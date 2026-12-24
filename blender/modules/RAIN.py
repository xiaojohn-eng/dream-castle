# -*- coding: utf-8 -*-
"""
RAIN.py —— 梦想城堡别墅 · 雨林玻璃地板房（F2_RAIN）+ 西北塔·雨林瀑布塔（F2_TNW）

范围（建模说明书 2.9 + 改动）：
  - F2_RAIN：36 mm 钢化夹层防滑玻璃地板（约 1 m 格黑钢框 + 深色胶缝，每 5 块 1 块可掀检修板）、
    玻璃下 1.2 m 雨林景箱（+3.75~+4.95，底板 3.60~3.75 在一层吊顶 3.55 之上）：苔藓地形、小溪、石头、枯枝、
    真植物（蕨类、龟背竹、红掌叶丛代海芋、竹芋、凤梨、兰花、常春藤垂挂）、雾、藏 12 只小动物、景箱灯；
    四周植物墙、吊顶、灯、长凳和地垫。
  - F2_TNW：整面绿植墙 + 北墙小瀑布落进石砌水池（经地面下暗管流进景箱西北角石缝，变成景箱小溪）、防滑石材地面、吊顶、灯。
  不建：墙、楼板、门窗（SHELL_A/SHELL_B）；一层吊顶（一层室内块）；雨林小阳台（在范围外）。
两个版本：
  - 高精版 RAIN.blend：集合 RAIN（网页版内容）+ 集合 RAIN_高精（加密植物、植物墙真植物、体积雾、补灯），只进 .blend 和检查图。
  - 网页版 RAIN.glb：只导集合 RAIN，重素材换减面网格；手机版 RAIN-手机.glb 再减到约 29%。
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/RAIN.py" -- [--quick] [--no-render] [--no-export]
"""
import os
import sys
import json
import math
import random
import time

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy        # noqa: E402
import bmesh      # noqa: E402
from mathutils import Vector, Quaternion, Matrix   # noqa: E402
import kit        # noqa: E402
import mat        # noqa: E402
import plan       # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import RAIN_flora as F   # noqa: E402
import RAIN_flora_hi as HF   # noqa: E402

CODE = "RAIN"
NAME_ZH = "雨林玻璃地板房"
ROOM, TOWER = "F2_RAIN", "F2_TNW"
FZ = 4.95                 # 二层完成面
GLASS_T = 0.036
GB = FZ - GLASS_T         # 玻璃底 = 钢框顶 4.914
FR_W, FR_D = 0.06, 0.18   # 钢格梁 宽、高
FR_BOT = GB - FR_D        # 4.734
TRAY0, TRAY1 = 3.60, 3.75 # 景箱底板（一层吊顶底 3.55，留 5 cm 给吊顶板）
BOXW = 0.10               # 景箱侧壁厚（做在板洞里，E30）
CEIL = 8.75
WORK = os.path.join(ROOT, "_work_rain")
TEX = os.path.join(ROOT, "assets", "r5", "RAIN", "植物墙_亮.jpg")
HI = None                 # 高精集合
T0 = time.time()
NOTES = []


def note(s):
    NOTES.append(s)
    kit.log(s)


# ----------------------------------------------------------------------------- 几何小工具
def inset(poly, d):
    """多边形向里缩 d（照 SHELL_A.py 的同名函数抄：角点按两边法线斜接）。"""
    a = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    if a < 0:
        poly = poly[::-1]
    out = []
    n = len(poly)
    for i in range(n):
        pp, p, pn = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        e1 = (p - pp).normalized()
        e2 = (pn - p).normalized()
        n1 = Vector((-e1.y, e1.x))
        n2 = Vector((-e2.y, e2.x))
        k = d / (1 + n1.dot(n2))
        q = p + (n1 + n2) * k
        out.append((round(q.x, 6), round(q.y, 6)))
    return out


class MB:
    """简单网格拼装器：盒子、多边形面，按材质序号分面；最后一次建成物体（米制 UV）。"""

    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def box(self, x0, y0, z0, x1, y1, z1, mi=0):
        b = len(self.v)
        for z in (z0, z1):
            self.v += [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.f.append(tuple(b + i for i in q))
            self.m.append(mi)

    def cyl(self, cx, cy, z0, z1, r, n=12, mi=0):
        b = len(self.v)
        for z in (z0, z1):
            for k in range(n):
                a = 2 * math.pi * k / n
                self.v.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
        self.f.append(tuple(b + k for k in reversed(range(n))))
        self.m.append(mi)
        self.f.append(tuple(b + n + k for k in range(n)))
        self.m.append(mi)
        for k in range(n):
            k2 = (k + 1) % n
            self.f.append((b + k, b + k2, b + n + k2, b + n + k))
            self.m.append(mi)

    def obj(self, name, mats, coll=None, uv="auto"):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.update()
        for m in mats:
            me.materials.append(mat.get(m) if isinstance(m, str) else m)
        for p, mi in zip(me.polygons, self.m):
            p.material_index = mi
        o = bpy.data.objects.new(name, me)
        (coll or kit_coll()).objects.link(o)
        kit.uv_world_box(o, uv)
        return o


_CUR = {"c": None}


def kit_coll():
    return _CUR["c"]


def use(c):
    _CUR["c"] = c
    kit.use(c)


def paint(hexc, rough, name, **kw):
    return mat.paint(hexc, rough, name="RAIN_" + name, **kw)


def wb(o):
    """世界包围盒（不依赖 view_layer.update：用 matrix_basis；只给无父物体用）。"""
    M = o.matrix_basis
    ps = [M @ Vector(c) for c in o.bound_box]
    return (Vector((min(p.x for p in ps), min(p.y for p in ps), min(p.z for p in ps))),
            Vector((max(p.x for p in ps), max(p.y for p in ps), max(p.z for p in ps))))


def ray_down(x, y, z0=4.70):
    """从 z0 往下打射线取第一个「承托面」（跳过植物、水、雾、立柱等 x_skipray 物体）。"""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    org = Vector((x, y, z0))
    for _ in range(16):
        hit, loc, nrm, idx, ob, mtx = sc.ray_cast(dg, org, Vector((0, 0, -1)), distance=6.0)
        if not hit:
            return None
        if ob is not None and ob.original.get("x_skipray"):
            org = loc - Vector((0, 0, 1e-4))
            continue
        return loc.z
    return None


def settle(o, sink=0.005, z0=4.70):
    """把物体落到它中心正下方的承托面上（物体最低点 = 承托面 − sink）。返回承托面高。"""
    lo, hi = wb(o)
    cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    zs = ray_down(cx, cy, z0)
    if zs is None:
        kit.warn("落不下：%s" % o.name)
        return None
    o.location.z += (zs - sink) - lo.z
    return zs


# ----------------------------------------------------------------------------- 总图数据
R = plan.room(ROOM)
RT = plan.room(TOWER)
HOLE = inset(R["polygon"], 0.35)           # SHELL_A 二层板景箱洞（与 SHELL_A.py 同法）
BOXIN = inset(HOLE, BOXW)                   # 景箱净空（侧壁内皮）
XL = [-23.65 + 0.875 * k for k in range(5)] + [-20.15 + 0.975 * k for k in range(1, 9)]
YL = [13.35 + 0.975 * k for k in range(9)] + [21.15 + 0.875 * k for k in range(1, 5)]
NOTCH_X, NOTCH_Y = -20.15, 21.15


def in_hole(x, y):
    return (-23.65 <= x <= -12.35 and 13.35 <= y <= 21.15) or (-20.15 <= x <= -12.35 and 21.15 <= y <= 24.65)


def room_inner():
    """F2_RAIN 墙内皮多边形：西 0.6/北 0.6 外墙、南 0.12 玻璃墙、东和塔两面 0.2 内墙。"""
    return [(-12.1, 24.7), (-20.4, 24.7), (-20.4, 21.4), (-23.7, 21.4), (-23.7, 13.06), (-12.1, 13.06)]


# 小溪（景箱里，西北角石缝涌出，弯到东南角小潭）
STREAM = [(-22.95, 20.70), (-22.45, 20.25), (-21.65, 19.80), (-20.65, 19.55), (-19.55, 19.85), (-18.45, 20.35),
          (-17.25, 20.30), (-16.35, 19.55), (-15.95, 18.35), (-15.35, 17.25), (-14.35, 16.45), (-13.65, 15.45),
          (-13.30, 14.45)]
POOL_C, POOL_R = (-13.25, 14.30), 0.62


def catmull(pts, n_per=6):
    P = [Vector(p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        p0 = P[i - 1] if i > 0 else P[i]
        p1, p2 = P[i], P[i + 1]
        p3 = P[i + 2] if i + 2 < len(P) else P[i + 1]
        for k in range(n_per):
            t = k / n_per
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return out


SPL = catmull(STREAM, 8)


def dist_stream(x, y):
    p = Vector((x, y))
    best = 1e9
    for i in range(len(SPL) - 1):
        a, b = SPL[i].to_2d(), SPL[i + 1].to_2d()
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        best = min(best, (a + ab * t - p).length)
    best = min(best, max(0.0, (p - Vector(POOL_C)).length - POOL_R + 0.18))
    return best


MOUNDS = []


def init_mounds():
    rng = random.Random(11)
    for _ in range(26):
        x, y = rng.uniform(-23.4, -12.6), rng.uniform(13.6, 24.4)
        if in_hole(x, y):
            MOUNDS.append((x, y, rng.uniform(0.6, 1.5), rng.uniform(0.04, 0.16)))


def ss(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)




# ----------------------------------------------------------------------------- 1 玻璃地板和钢格框
def build_glass_floor(coll):
    use(coll)
    cells = []
    for i in range(len(XL) - 1):
        for j in range(len(YL) - 1):
            cx, cy = (XL[i] + XL[i + 1]) / 2, (YL[j] + YL[j + 1]) / 2
            if in_hole(cx, cy):
                cells.append((i, j))
    # 钢格梁：每条格线一根（边线贴洞口往里放），节点处 3×3 根立柱落到景箱底板
    fr = MB()
    jt = MB()
    hw = FR_W / 2

    def xspan(y):
        return (-23.65, -12.35) if y <= NOTCH_Y + 1e-6 else (NOTCH_X, -12.35)

    def yspan(x):
        return (13.35, 24.65) if x >= NOTCH_X - 1e-6 else (13.35, NOTCH_Y)
    for x in XL:
        y0, y1 = yspan(x)
        if abs(x - NOTCH_X) < 1e-6:
            y0, y1 = 13.35, 24.65
        cxm = x + hw if abs(x - XL[0]) < 1e-6 else (x - hw if abs(x - XL[-1]) < 1e-6 else x)
        fr.box(cxm - hw, y0, FR_BOT, cxm + hw, y1, GB, 0)
        if 0 < XL.index(x) < len(XL) - 1:
            jt.box(x - 0.006, y0 + 0.01, GB, x + 0.006, y1 - 0.01, FZ - 0.002, 0)
    for y in YL:
        x0, x1 = xspan(y)
        if abs(y - NOTCH_Y) < 1e-6:
            x0, x1 = -23.65, -12.35
        cym = y + hw if abs(y - YL[0]) < 1e-6 else (y - hw if abs(y - YL[-1]) < 1e-6 else y)
        if abs(y - NOTCH_Y) < 1e-6:
            # 缺角处：x<-20.15 段是洞口边（往南放），x>-20.15 段是内格线
            fr.box(-23.65, y - FR_W, FR_BOT, NOTCH_X, y, GB, 0)
            fr.box(NOTCH_X, y - hw, FR_BOT, -12.35, y + hw, GB, 0)
            jt.box(NOTCH_X + 0.01, y - 0.006, GB, -12.36, y + 0.006, FZ - 0.002, 0)
            continue
        fr.box(x0, cym - hw, FR_BOT, x1, cym + hw, GB, 0)
        if 0 < YL.index(y) < len(YL) - 1:
            jt.box(x0 + 0.01, y - 0.006, GB, x1 - 0.01, y + 0.006, FZ - 0.002, 0)
    # 缺角处竖向洞口边：x=-20.15、y 21.15~24.65 段已由格线覆盖；再给它往东半宽一点不用改
    # 洞口一圈胶缝（玻璃和石材收边之间）
    for (x0, y0, x1, y1) in ((-23.65, 13.35, -12.35, 13.362), (-23.65, 13.35, -23.638, NOTCH_Y),
                             (-12.362, 13.35, -12.35, 24.65), (NOTCH_X, 24.638, -12.35, 24.65),
                             (NOTCH_X, NOTCH_Y, NOTCH_X + 0.012, 24.65), (-23.65, NOTCH_Y - 0.012, NOTCH_X, NOTCH_Y)):
        jt.box(x0, y0, GB, x1, y1, FZ - 0.002, 0)
    posts = []
    for i in (3, 6, 9):
        for j in (3, 6, 10):
            x, y = XL[i], YL[j]
            if in_hole(x, y) and not (x < NOTCH_X and y > NOTCH_Y):
                fr.box(x - 0.04, y - 0.04, TRAY1, x + 0.04, y + 0.04, FR_BOT, 0)
                posts.append((x, y))
    frame = fr.obj("RAIN_玻璃地板_钢格框", [beam_mat()])
    beam_uv(frame)
    kit.bevel(frame, 0.003, 1)
    kit.tag(frame, room=ROOM, level="F2", label_zh="玻璃地板钢格框（钢梁，苔绿饰面、两侧垂叶）", collide=True, x_skipray=True,
            x_note="主梁 60×180，格内 0.875~0.975 m，节点 9 根 80×80 立柱落在景箱底板")
    joints = jt.obj("RAIN_玻璃地板_胶缝", [paint("#7E8C74", 0.6, "胶缝_浅苔灰")])
    kit.tag(joints, role="floor", room=ROOM, level="F2", label_zh="玻璃间结构胶缝（浅苔灰）", x_skipray=True)
    # 玻璃板：普通板合成一个网格；检修板每块单独（可点）
    gl = MB()
    access = []
    for (i, j) in cells:
        x0, x1 = XL[i] + 0.006, XL[i + 1] - 0.006
        y0, y1 = YL[j] + 0.006, YL[j + 1] - 0.006
        if i == 0:
            x0 = XL[0] + 0.012
        if i == len(XL) - 2:
            x1 = XL[-1] - 0.012
        if j == 0:
            y0 = YL[0] + 0.012
        if YL[j + 1] >= 24.65 - 1e-6 or (XL[i + 1] <= NOTCH_X + 1e-6 and abs(YL[j + 1] - NOTCH_Y) < 1e-6):
            y1 = YL[j + 1] - 0.012
        if abs(XL[i] - NOTCH_X) < 1e-6 and YL[j] >= NOTCH_Y - 1e-6:
            x0 = NOTCH_X + 0.012
        if (i + 2 * j) % 5 == 2:
            access.append((i, j, x0, y0, x1, y1))
        else:
            gl.box(x0, y0, GB, x1, y1, FZ, 0)
    g = gl.obj("RAIN_玻璃地板", [glass_hi()])
    kit.tag(g, role="glass", room=ROOM, level="F2", collide=True, x_skipray=True,
            label_zh="36 mm 钢化均质夹层防滑玻璃（三层 12 mm，表面釉点防滑）", web_role="clip_skip",
            x_pane_uv="u=列号+格内0~1, v=行号+格内0~1")
    pane_uv(g)
    rim_m = paint("#C8B98E", 0.35, "检修板_香槟钢边", metallic=1.0)
    for n, (i, j, x0, y0, x1, y1) in enumerate(access):
        m = MB()
        m.box(x0 + 0.004, y0 + 0.004, GB, x1 - 0.004, y1 - 0.004, FZ - 0.001, 0)
        # 拉丝钢边框（板四周 15 mm）+ 两个平嵌提手座
        for (a0, b0, a1, b1) in ((x0, y0, x1, y0 + 0.015), (x0, y1 - 0.015, x1, y1), (x0, y0, x0 + 0.015, y1),
                                 (x1 - 0.015, y0, x1, y1)):
            m.box(a0, b0, GB, a1, b1, FZ, 1)
        cx = (x0 + x1) / 2
        for dy in (0.12, -0.12):
            yy = (y0 + 0.07) if dy > 0 else (y1 - 0.07)
            m.cyl(cx, yy, FZ - 0.004, FZ - 0.0005, 0.022, 12, 1)
        o = m.obj("RAIN_检修板_%02d" % (n + 1), [glass_hi(), rim_m])
        pane_uv(o)
        kit.tag(o, x_pane_col=i, x_pane_row=j)
        kit.tag(o, role="glass", room=ROOM, level="F2", collide=True, clickable=True, x_skipray=True,
                label_zh="可掀检修板 %d（吸盘提起，下面是景箱）" % (n + 1))
    note("玻璃地板：%d 块（%d 块普通 + %d 块可掀检修板，约每 %.1f 块 1 块），格 0.875~0.975 m（洞口 11.3 m 按缺角线均分）"
         % (len(cells), len(cells) - len(access), len(access), len(cells) / max(1, len(access))))
    return posts


# ----------------------------------------------------------------------------- 2 景箱：底板、侧壁、地形、小溪、石头、枯枝
def rock_mesh(seed, sub=2, flat=-0.35):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    ph = [rng.uniform(0, 6.28) for _ in range(9)]
    for v in bm.verts:
        p = v.co.normalized()
        n = (0.18 * math.sin(2.1 * p.x + ph[0]) * math.cos(1.7 * p.y + ph[1]) + 0.12 * math.sin(3.3 * p.z + ph[2])
             + 0.07 * math.sin(5.1 * p.x + 4.3 * p.y + ph[3]) + 0.05 * math.cos(7.7 * p.y - 6.1 * p.z + ph[4]))
        v.co = p * (1.0 + n)
        if v.co.z < flat:
            v.co.z = flat + (v.co.z - flat) * 0.15
    me = bpy.data.meshes.new("RAIN_石_%d" % seed)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me




ROCKXY = []


def near_rock(x, y, pad=0.15):
    return any(math.hypot(x - a, y - b) < r + pad for a, b, r in ROCKXY)


# ----------------------------------------------------------------------------- 3 植物
PLANT_H = {}      # 素材 id -> 原始高
PLANT_TRI = {}


def asset_h(aid):
    if aid not in PLANT_H:
        o = kit.place(aid, (0, 0, -50), 0, 1.0, kit_coll(), "RAIN_量高")
        lo, hi = wb(o)
        PLANT_H[aid] = (hi.z - lo.z, hi.x - lo.x, hi.y - lo.y)
        PLANT_TRI[aid] = sum(len(p.vertices) - 2 for p in o.data.polygons) if o.type == "MESH" else 0
        bpy.data.objects.remove(o, do_unlink=True)
    return PLANT_H[aid]








# ----------------------------------------------------------------------------- 4 小动物（藏在景箱里让孩子找）
ANIM_SRC = {}


def import_animal(key, length_m, tris):
    """导入下载的 Objaverse 模型：烘骨骼姿态、合成一个网格、底面中心落到原点、按身长缩放、减面。"""
    if key in ANIM_SRC:
        return ANIM_SRC[key]
    path = os.path.join(ROOT, "_work_rain", "glb", key + ".glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = []
    # 导入器给骨骼建的显示球（Icosphere、骨骼自定义形状）不是动物身体，剔掉（不剔会合成一个大白球）
    shapes = set()
    for o in new:
        if o.type == "ARMATURE" and o.pose:
            for pb in o.pose.bones:
                if pb.custom_shape is not None:
                    shapes.add(pb.custom_shape.name)
    for o in new:
        if o.type == "MESH" and not o.name.startswith("Icosphere") and o.name not in shapes:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            me.transform(o.matrix_world)
            no = bpy.data.objects.new("RAIN_动物_" + key, me)
            bpy.context.scene.collection.objects.link(no)
            meshes.append(no)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    if not meshes:
        raise RuntimeError("动物模型里没有网格：" + key)
    if len(meshes) > 1:
        with bpy.context.temp_override(active_object=meshes[0], object=meshes[0], selected_objects=meshes,
                                       selected_editable_objects=meshes):
            bpy.ops.object.join()
    o = meshes[0]
    me = o.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    L = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
    s = length_m / L
    me.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))))
    me.transform(Matrix.Scale(s, 4))
    nt = sum(len(p.vertices) - 2 for p in me.polygons)
    if nt > tris:
        md = o.modifiers.new("减面", "DECIMATE")
        md.ratio = tris / nt
        kit.apply_modifiers(o)
        me = o.data
    for p in me.polygons:
        p.use_smooth = True
    lib = bpy.data.collections.get("RAIN_动物库") or bpy.data.collections.new("RAIN_动物库")
    for c in list(o.users_collection):
        c.objects.unlink(o)
    lib.objects.link(o)
    ANIM_SRC[key] = o
    return o


ANIMALS = [  # key, 中文, 物种, 身长 m, 位置, 朝向, 方式
    ("frog_tree", "绿树蛙", "tree_frog", 0.09, (-17.30, 20.75), 200, "上"),
    ("frog_tree", "绿树蛙（小）", "tree_frog", 0.07, (-22.55, 20.55), 120, "上"),
    ("frog_dart", "蓝色箭毒蛙", "dart_frog", 0.06, (-15.80, 19.50), 30, "上"),
    ("frog_dart", "箭毒蛙（藏在凤梨边）", "dart_frog", 0.055, (-20.30, 14.55), 300, "上"),
    ("chameleon", "变色龙", "chameleon", 0.32, ("变色龙枝", 0.62), 0, "枝"),
    ("turtle_box", "箱龟", "box_turtle", 0.18, (-13.80, 14.95), 140, "上"),
    ("toucan", "巨嘴鸟", "toucan", 0.40, ("巨嘴鸟枝", 0.72), 0, "枝"),
    ("gecko", "大壁虎", "gecko", 0.26, (-12.45, 21.6), 0, "壁"),
    ("snail", "蜗牛", "snail", 0.07, (-20.45, 14.05), 80, "上"),
]




# ----------------------------------------------------------------------------- 5 植物墙、瀑布塔
def wall_mat():
    m = bpy.data.materials.get("RAIN_植物墙")
    if m:
        return m
    if not os.path.exists(TEX):
        kit.warn("植物墙贴图还没出：用常数绿")
        return paint("#2F4A26", 0.85, "植物墙_常数")
    m = bpy.data.materials.new("RAIN_植物墙")
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.5, 0.5, 1.0)
    im = nt.nodes.new("ShaderNodeTexImage")
    im.image = bpy.data.images.load(TEX, check_existing=True)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], im.inputs["Vector"])
    nt.links.new(im.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.78
    m["x_note"] = "素材库真植物密排俯拍的 2×2 m 无缝图（RAIN_植物墙贴图.py）"
    return m


FELT = None


def green_panel(p0, p1, z0, z1, ops, name, room, coll):
    """植物墙板：kit.wall（左侧 = 房间侧贴植物图），下沿挂不锈钢接水槽。"""
    use(coll)
    global FELT
    FELT = FELT or paint("#1F2419", 0.95, "种植毡_背")
    o = kit.wall(p0, p1, z0, z1, 0.05, ops, (wall_mat(), FELT, FELT, FELT), name)
    kit.tag(o, role="wall_mounted", room=room, level="F2", label_zh="植物墙（种植毡 + 滴灌）")
    d = Vector((p1[0] - p0[0], p1[1] - p0[1]))
    L = d.length
    d.normalize()
    nl = Vector((-d.y, d.x))
    # v2：接水槽落地、前面做成斜边（截面梯形：贴墙高到板底 z0，往外 0.20 m 斜下到地面），孩子不绊脚
    prof = [(0.0, FZ), (0.20, FZ), (0.06, z0), (0.0, z0)]
    mb = MB()
    P0, P1 = Vector((p0[0], p0[1])), Vector((p1[0], p1[1]))
    for P in (P0, P1):
        for n_, z_ in prof:
            q = P + nl * n_
            mb.v.append((q.x, q.y, z_))
    k = len(prof)
    mb.f.append(tuple(range(k)))
    mb.m.append(0)
    mb.f.append(tuple(k + i for i in reversed(range(k))))
    mb.m.append(0)
    for i in range(k):
        j = (i + 1) % k
        mb.f.append((i, k + i, k + j, j))
        mb.m.append(0)
    tr = mb.obj(name + "_接水槽", [paint("#8E9295", 0.32, "接水槽_不锈钢", metallic=1.0)], coll)
    me = tr.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    kit.tag(tr, role="wall_mounted", room=room, level="F2", label_zh="植物墙接水槽（落地斜边，不绊脚）")
    return o






def tower_walls():
    out = []
    for w in plan.walls_fixed("F2"):
        if "F2_TNW" in (w.get("rooms") or []) and w.get("kind") == "exterior":
            out.append(w)
    return out




# ----------------------------------------------------------------------------- 6 地面收边、塔地面、吊顶、灯、家具、雾
def clip_convex(poly, clip):
    out = poly
    n = len(clip)
    for i in range(n):
        a, b = Vector(clip[i]), Vector(clip[(i + 1) % n])
        inp = out
        out = []
        if not inp:
            break

        def ins(p):
            return (b.x - a.x) * (p[1] - a.y) - (b.y - a.y) * (p[0] - a.x) >= -1e-9

        def inter(p, q):
            p, q = Vector(p), Vector(q)
            r = q - p
            s = b - a
            den = r.x * s.y - r.y * s.x
            t = ((a.x - p.x) * s.y - (a.y - p.y) * s.x) / den
            return tuple(p + r * t)
        for j in range(len(inp)):
            cur, prev = inp[j], inp[j - 1]
            if ins(cur):
                if not ins(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif ins(prev):
                out.append(inter(prev, cur))
    return out










# ----------------------------------------------------------------------------- 7 自查（口径）
def my_zone_check(coll, tol=0.05):
    zones = [dict(polygon=z["polygon"], z=z["z"]) for z in plan.zones(CODE)] + [dict(polygon=HOLE, z=[3.55, 4.95])]
    dg = bpy.context.evaluated_depsgraph_get()

    def inside(p):
        return any(z["z"][0] - tol <= p.z <= z["z"][1] + tol and plan.point_in_polygon((p.x, p.y), z["polygon"], tol)
                   for z in zones)
    bad = []
    for o in coll.all_objects:
        if o.type not in ("MESH", "LIGHT", "EMPTY") or kit.is_preview(o):
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box] if o.type == "MESH" else [o.matrix_world.translation]
        if all(inside(p) for p in pts):
            continue
        if o.type == "MESH":
            ev = o.evaluated_get(dg)
            vs = ev.data.vertices
            step = max(1, len(vs) // 20000)
            vout = sum(0 if inside(ev.matrix_world @ vs[i].co) else 1 for i in range(0, len(vs), step))
            if vout == 0:
                continue
        else:
            vout = 1
        bad.append(dict(name=o.name, verts_out=vout))
    return bad


def tri_report(coll, top=25):
    dg = bpy.context.evaluated_depsgraph_get()
    agg = {}
    for o in coll.all_objects:
        if o.type != "MESH":
            continue
        t = sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).data.polygons)
        key = o.get("asset") or o.name.split("_")[1] if "_" in o.name else o.name
        agg[key] = agg.get(key, 0) + t
    return sorted(agg.items(), key=lambda kv: -kv[1])[:top]


def make_proxy(me, target, suffix):
    nt = sum(len(p.vertices) - 2 for p in me.polygons)
    if nt <= target:
        return me
    # 临时物体直接挂场景根集合（上一版挂新建子集合时没进依赖图，减面没生效），用 kit.apply_modifiers 烘
    t = bpy.data.objects.new("tmpdec", me.copy())
    bpy.context.scene.collection.objects.link(t)
    md = t.modifiers.new("dec", "DECIMATE")
    md.ratio = target / nt
    bpy.context.view_layer.update()
    kit.apply_modifiers(t)
    new = t.data
    bpy.data.objects.remove(t, do_unlink=True)
    new.name = me.name + suffix
    got = sum(len(p.vertices) - 2 for p in new.polygons)
    if got > target * 1.5:
        kit.warn("减面没到位：%s %d → %d（目标 %d）" % (me.name, nt, got, target))
    return new


WEB_TARGET = {"rf_fern": 1000, "rf_monstera": 2600, "rf_anthurium": 2200, "rf_calathea": 1600, "rf_bromeliad": 2200,
              "rf_orchid": 1200, "rf_ivy": 1044, "动物": 1400}
MOBILE_DROP = ("RAIN_动物_10_小鸟", "RAIN_动物_12_橙色帝王蝶")

# v3b：瀑布池卵石。参数由 build_tower 填；高精网格在 build_tower 做，网页、手机网格在 to_web 按档另做
PEB = {}
PEB_TINT = [("灰", (0.80, 0.80, 0.78)), ("米黄", (1.08, 0.97, 0.80)), ("深灰", (0.50, 0.50, 0.50)),
            ("褐灰", (0.88, 0.76, 0.63))]
PEB_WEB = [("灰", "#8C877D"), ("米黄", "#B3A58C"), ("深灰", "#5F5E5A"), ("褐灰", "#8A7866")]


def pebble_mesh(name, subdiv, amp, mats):
    """卵石合成一个网格。每颗：二十面球按档细分 → 低频噪声起伏、一头大一头小 → 压扁、转向 → 底面落到格栅上（压进 2 mm）。"""
    from mathutils import noise as mnoise
    bm = bmesh.new()
    for x, y, rot, sx, sy, sz, off, taper, k in PEB["list"]:
        vs = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)["verts"]
        o3 = Vector((off, off * 0.7, off * 1.3))
        for q in vs:
            c = q.co.copy()
            c = c * (1.0 + amp * mnoise.noise(c * 1.5 + o3))
            c.x *= 1.0 + taper * c.y
            q.co = c
        M = Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bmesh.ops.transform(bm, matrix=M, verts=vs)
        dz = PEB["z0"] - min(q.co.z for q in vs)
        for q in vs:
            q.co.z += dz
        for f in {f for q in vs for f in q.link_faces}:
            f.material_index = k
            f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    return me


def tint_mat(base, name, col):
    """库材质拷一份，底色乘一个色调（高精卵石 4 种颜色）。库材质本身不动。"""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = base.copy()
    m.name = name
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    inp = bsdf.inputs["Base Color"]
    if not inp.is_linked:
        c = inp.default_value
        inp.default_value = (c[0] * col[0], c[1] * col[1], c[2] * col[2], 1.0)
        return m
    src = inp.links[0].from_socket
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    sk = {s.identifier: s for s in mix.inputs}
    sk.get("Factor_Float", mix.inputs[0]).default_value = 1.0
    nt.links.new(src, sk.get("A_Color", mix.inputs[6]))
    sk.get("B_Color", mix.inputs[7]).default_value = (col[0], col[1], col[2], 1.0)
    out = next((s for s in mix.outputs if s.identifier == "Result_Color"), mix.outputs[2])
    nt.links.new(out, inp)
    return m




# ----------------------------------------------------------------------------- v4 材质
def vc_mat(name, rough=0.55, emis=0.0, spec=0.3):
    """顶点色材质（颜色属性 Col）。emis>0 只给 Cycles / EEVEE 高精版（glTF 不导顶点色自发光）。"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    at = nt.nodes.new("ShaderNodeVertexColor")
    at.layer_name = "Col"
    nt.links.new(at.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = spec
    if emis:
        nt.links.new(at.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emis
    m.use_backface_culling = False
    return m


def glow_mat(name, hexc, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    c = F.lin(hexc)
    bs.inputs["Base Color"].default_value = c
    bs.inputs["Emission Color"].default_value = c
    bs.inputs["Emission Strength"].default_value = strength
    bs.inputs["Roughness"].default_value = 0.5
    m.use_backface_culling = False
    return m


def flora_mats(web=False):
    if web:
        return [vc_mat("RAIN_花叶_网页", 0.6, 0.0), glow_mat("RAIN_发光青_网页", "#56F0E6", 1.2),
                glow_mat("RAIN_发光粉_网页", "#FF7BF2", 1.2)]
    return [vc_mat("RAIN_花叶", 0.55, 0.0), glow_mat("RAIN_发光青", "#56F0E6", 0.45), glow_mat("RAIN_发光粉", "#FF7BF2", 0.45)]


def glass_hi():
    """低反射超白夹层玻璃（Cycles / EEVEE）：几乎全透，只留 3.5% 淡反射，看得见下面的花。"""
    m = bpy.data.materials.get("RAIN_低反射玻璃")
    if m:
        return m
    m = bpy.data.materials.new("RAIN_低反射玻璃")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = nt.nodes.get("Material Output")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.93, 0.985, 0.965, 1.0)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Color"].default_value = (1, 1, 1, 1)
    gl.inputs["Roughness"].default_value = 0.06
    mx = nt.nodes.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.022
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = True
    m["x_note"] = "低反射超白夹胶玻璃：反射约 2%"
    return m


def glass_web():
    m = bpy.data.materials.get("RAIN_低反射玻璃_网页")
    if m:
        return m
    m = bpy.data.materials.new("RAIN_低反射玻璃_网页")
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.75, 0.90, 0.86, 1.0)
    bs.inputs["Alpha"].default_value = 0.07
    bs.inputs["Roughness"].default_value = 0.30
    bs.inputs["IOR"].default_value = 1.25
    bs.inputs["Specular IOR Level"].default_value = 0.12
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = True
    return m


def mesh_obj(name, geo, mats, coll, label=None, **tags):
    me = geo.mesh(name, mats)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    if label:
        tags["label_zh"] = label
    if tags:
        kit.tag(o, **tags)
    return o


def vnoise(x, y, s=1.0, seed=0.0):
    from mathutils import noise as mnoise
    return mnoise.noise(Vector((x * s + seed * 7.1, y * s + seed * 3.3, seed)))


# ----------------------------------------------------------------------------- v4 地形高
TER0 = 4.45               # 花床基准（花头顶到玻璃下 3~15 cm）
WATER_Z = 4.31


def ground_h(x, y):
    """花床地形高（不含石头）：4.45 打底 + 苔藓土包 + 靠壁略高 + 小溪挖到 4.25。"""
    h = TER0 + 0.045 * vnoise(x, y, 4.2, 51) + 0.02 * vnoise(x, y, 11.0, 52)
    for mx, my, r, a in MOUNDS:
        d2 = ((x - mx) ** 2 + (y - my) ** 2) / (r * r)
        if d2 < 4:
            h += a * 0.6 * math.exp(-d2 * 1.6)
    d_edge = min(x - (-23.55), (-12.45) - x, y - 13.45, (24.55 - y) if x > -20.05 else (21.05 - y),
                 (x - (-20.05)) if y > 21.05 else 9)
    h += 0.08 * (1 - ss(0.0, 0.6, d_edge))
    h = min(h, 4.60)
    ds = dist_stream(x, y)
    dsrc = math.hypot(x + 23.1, y - 20.85)
    bed = 4.24
    if dsrc < 0.9:
        bed = 4.24 + 0.22 * (1 - ss(0.1, 0.9, dsrc))
    k = ss(0.14, 0.52, ds)
    return bed + (h - bed) * k


# ----------------------------------------------------------------------------- v4 动物位置
PERCH = {  # 动物序号 -> (x, y, 站点高)
    1: (-17.30, 20.95, 4.73), 2: (-22.30, 20.45, 4.74), 3: (-15.70, 19.85, 4.74), 4: (-20.22, 14.55, 4.76),
    6: (-13.80, 14.95, 4.72), 9: (-20.45, 14.05, 4.74),
}
CLEAR = [(x, y, 0.27) for x, y, _ in PERCH.values()] + [(-19.00, 14.95, 0.25), (-18.05, 15.55, 0.28), (-20.70, 16.55, 0.30),
                                                        (-21.25, 16.05, 0.20), (-12.60, 21.60, 0.30), (-16.60, 22.60, 0.22),
                                                        (-21.90, 18.90, 0.22)]


# ----------------------------------------------------------------------------- v4 自制贴图
TEXR = os.path.join(ROOT, "assets", "r5", "RAIN")


def tex_mat(name, file, rough, emis, alpha=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(os.path.join(TEXR, file), check_existing=True)
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tx.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = emis
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.2
    if alpha:
        nt.links.new(tx.outputs["Alpha"], bs.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = False
    return m


def beam_mat():
    return tex_mat("RAIN_梁边花叶", "梁边花叶.jpg", 0.85, 0.16)


def beam_uv(o):
    """钢梁贴图坐标：侧面整条花叶（1.44 m 一循环、高 0.18），顶面取上沿那条苔藓小叶。"""
    me = o.data
    uvl = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal
        cos = [me.vertices[me.loops[i].vertex_index].co for i in p.loop_indices]
        ex = max(c.x for c in cos) - min(c.x for c in cos)
        ey = max(c.y for c in cos) - min(c.y for c in cos)
        for i, c in zip(p.loop_indices, cos):
            if abs(n.z) > 0.7:
                along, across = (c.x, c.y - min(q.y for q in cos)) if ex >= ey else (c.y, c.x - min(q.x for q in cos))
                uvl.data[i].uv = (along / 1.44, 0.62 + 0.36 * min(1.0, across / 0.06))
            else:
                along = c.x if abs(n.y) > abs(n.x) else c.y
                uvl.data[i].uv = (along / 1.44, (c.z - FR_BOT) / (GB - FR_BOT))


def beam_mat_web():
    return add_nr(tex_mat("RAIN_梁边花叶_网页", "梁边花叶.jpg", 0.85, 0.28), "梁边花叶")


def scan_mat():
    """扫描真叶子贴图 × 顶点色（冷暖深浅）。"""
    m = bpy.data.materials.get("RAIN_扫描叶")
    if m:
        return m
    m = tex_mat("RAIN_扫描叶", "扫描叶.jpg", 0.52, 0.07)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    at = nt.nodes.new("ShaderNodeVertexColor")
    at.layer_name = "Col"
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 1.0
    nt.links.new(tx.outputs["Color"], mx.inputs[6])
    nt.links.new(at.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Specular IOR Level"].default_value = 0.4
    m.use_backface_culling = False
    return m


CARD = {}


def card_mat(mobile):
    name = "RAIN_花卡_手机" if mobile else "RAIN_花卡_网页"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = tex_mat(name, "花卡图集_手机.png" if mobile else "花卡图集.png", 0.75, 0.34)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    rd = nt.nodes.new("ShaderNodeMath")
    rd.operation = "ROUND"
    nt.links.new(tx.outputs["Alpha"], rd.inputs[0])
    nt.links.new(rd.outputs[0], bs.inputs["Alpha"])
    m.use_backface_culling = False
    if not mobile:
        add_nr(m, "花卡图集", 0.8)
    return m


def card_proto(kind, mobile):
    """网页 / 手机花：细花从正上方拍的透明贴片。桌面 = 略拱的一片 + 下面一片（10 三角），手机 = 一片（2 三角）。"""
    k = (kind, mobile)
    if k not in CARD:
        import json
        J = json.load(open(os.path.join(TEXR, "花卡.json"), encoding="utf-8"))
        i = J["order"].index(kind)
        inf = J["info"][kind]
        n, cell, full = J["n"], J["cell"], J["full"]
        cl, rw = i % n, i // n
        S, cx, cy, zt = inf["size"], inf["cx"], inf["cy"], inf["zmax"]
        vs, uvs, fs = [], [], []

        def grid(nu, zf, rot, sc):
            base = len(vs)
            c, s = math.cos(rot), math.sin(rot)
            for j in range(nu + 1):
                for q in range(nu + 1):
                    tx, ty = q / nu, j / nu
                    lx, ly = (tx - 0.5) * S * sc, (ty - 0.5) * S * sc
                    r2 = ((tx - 0.5) ** 2 + (ty - 0.5) ** 2) * 2
                    vs.append((cx + lx * c - ly * s, cy + lx * s + ly * c, zf(r2)))
                    uvs.append(((4 + cl * cell + tx * cell) / full, 1 - (4 + rw * cell + (1 - ty) * cell) / full))
            for j in range(nu):
                for q in range(nu):
                    a = base + j * (nu + 1) + q
                    fs.append((a, a + 1, a + nu + 2, a + nu + 1))
        if mobile:
            grid(1, lambda r2: zt * 0.74, 0.0, 1.0)
        else:
            grid(2, lambda r2: zt * (0.86 - 0.20 * r2), 0.0, 1.0)
            grid(1, lambda r2: zt * 0.36, 0.8, 0.94)
        me = bpy.data.meshes.new("RAIN_花原型_%s_c%s" % (kind, "m" if mobile else "d"))
        me.from_pydata(vs, [], fs)
        lay = me.uv_layers.new(name="UVMap")
        for lp in me.loops:
            lay.data[lp.index].uv = uvs[lp.vertex_index]
        me.materials.append(card_mat(mobile))
        CARD[k] = (me, max(v[2] for v in vs))
    return CARD[k]


def pebble_bed_mat():
    m = bpy.data.materials.get("RAIN_溪底卵石")
    if m:
        return m
    m = bpy.data.materials.new("RAIN_溪底卵石")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(os.path.join(TEXR, "溪底卵石.jpg"), check_existing=True)
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    nn = nt.nodes.new("ShaderNodeTexImage")
    nn.image = bpy.data.images.load(os.path.join(TEXR, "溪底卵石_normal.jpg"), check_existing=True)
    nn.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["Roughness"].default_value = 0.4
    return m


def water_nmap(nt, strength):
    nn = nt.nodes.new("ShaderNodeTexImage")
    nn.image = bpy.data.images.load(os.path.join(TEXR, "水波_normal.png"), check_existing=True)
    nn.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = strength
    nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
    return nm


def stream_mat():
    """清水：几乎全透 + 细波纹高光。"""
    m = bpy.data.materials.get("RAIN_溪水")
    if m:
        return m
    m = bpy.data.materials.new("RAIN_溪水")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = nt.nodes.get("Material Output")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.84, 0.965, 0.95, 1.0)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.04
    nm = water_nmap(nt, 0.55)
    nt.links.new(nm.outputs["Normal"], gl.inputs["Normal"])
    mx = nt.nodes.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.14
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    return m


def stream_web():
    m = bpy.data.materials.get("RAIN_溪水_网页")
    if m:
        return m
    m = bpy.data.materials.new("RAIN_溪水_网页")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.45, 0.80, 0.82, 1.0)
    bs.inputs["Alpha"].default_value = 0.20
    bs.inputs["Roughness"].default_value = 0.05
    nm = water_nmap(nt, 0.6)
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    m.surface_render_method = "BLENDED"
    return m


# ----------------------------------------------------------------------------- 2.7 甲：带纹理的料
UVS = {"碎叶": 0.9, "泥土": 0.8, "树皮": 0.55, "卵石": 0.45, "苔藓": 0.5, "石板": 1.1, "木": 0.8, "灰浆": 1.8, "绒": 0.16}


def img_node(nt, file, data=False):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(os.path.join(TEXR, file), check_existing=True)
    if data:
        n.image.colorspace_settings.name = "Non-Color"
    return n


def add_nr(m, stem, strength=1.0):
    """给料接上法线图、粗糙度图。"""
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    if bs is None or bs.inputs["Normal"].is_linked:
        return m
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = strength
    nt.links.new(img_node(nt, stem + "_normal.jpg", True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    sp = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(img_node(nt, stem + "_rough.jpg", True).outputs["Color"], sp.inputs[0])
    nt.links.new(sp.outputs[1], bs.inputs["Roughness"])
    return m


def pbr_mat(key, tint=None):
    """tint=None → 颜色图 × 顶点色；否则 颜色图 × 料色。"""
    name = "RAIN_料_%s_%s" % (key, "顶点色" if tint is None else "%02X%02X%02X" % tuple(int(255 * min(1, max(0, v)) ** (1 / 2.2)) for v in tint[:3]))
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = img_node(nt, "料_%s.jpg" % key)
    if key in ("木", "碎叶"):
        nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    else:
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        nt.links.new(tx.outputs["Color"], mx.inputs[6])
        if tint is None:
            at = nt.nodes.new("ShaderNodeVertexColor")
            at.layer_name = "Col"
            nt.links.new(at.outputs["Color"], mx.inputs[7])
        else:
            mx.inputs[7].default_value = (min(1, tint[0] * 1.12), min(1, tint[1] * 1.12), min(1, tint[2] * 1.12), 1.0)
        nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Specular IOR Level"].default_value = 0.3
    m.use_backface_culling = False
    add_nr(m, "料_%s" % key, 1.0)
    return m


TEX_BY_MAT = {"RAIN_防滑石材_苔灰": "石板", "RAIN_石板_0": "石板", "RAIN_石板_1": "石板", "RAIN_石板_2": "石板", "RAIN_石板_3": "石板",
              "RAIN_石缝青苔": "苔藓", "RAIN_柚木": "木", "RAIN_吊顶_雨林天青": "灰浆", "RAIN_景箱内壁_苔绿防水板": "苔藓",
              "RAIN_景箱底_种植土": "泥土", "RAIN_枯枝_灰褐": "树皮", "RAIN_种植毡_背": "苔藓"}
TEX_BY_OBJ = (("RAIN_景箱地形", "碎叶"), ("RAIN_大树_", "树皮"), ("RAIN_藤蔓", "树皮"), ("RAIN_溪边卵石", "卵石"), ("RAIN_溪岸青苔", "苔藓"),
              ("RAIN_歇脚土墩", "苔藓"), ("RAIN_吊花球", "苔藓"), ("RAIN_趴看地垫", "绒"), ("RAIN_鹦鹉", "绒"), ("RAIN_空中蝴蝶", "绒"))


def box_uv(me, polys, scale, mw):
    lay = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    for p in polys:
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            co = mw @ me.vertices[me.loops[li].vertex_index].co
            u, v = (co.y, co.z) if ax == 0 else ((co.x, co.z) if ax == 1 else (co.x, co.y))
            lay.data[li].uv = (u / scale, v / scale)


def texturize(coll):
    """平涂料换成带颜色图、法线图、粗糙度图的料（高精、网页同一套）。"""
    bpy.context.view_layer.update()
    done = set()
    for o in coll.all_objects:
        if o.type != "MESH" or o.data.name in done:
            continue
        me = o.data
        done.add(me.name)
        for i, m in enumerate(me.materials):
            if m is None:
                continue
            new = None
            if m.name == "RAIN_花叶":
                key = next((k for pre, k in TEX_BY_OBJ if o.name.startswith(pre)), None)
                if key:
                    new = pbr_mat(key)
            elif m.name in TEX_BY_MAT or m.name.startswith("卵石_"):
                key = TEX_BY_MAT.get(m.name, "卵石")
                c = m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value
                new = pbr_mat(key, tuple(c))
            if new:
                box_uv(me, [p for p in me.polygons if p.material_index == i], UVS[key], o.matrix_world)
                me.materials[i] = new
    for name, stem, s in (("RAIN_梁边花叶", "梁边花叶", 1.0), ("RAIN_植物墙", "植物墙_亮", 1.0), ("RAIN_扫描叶", "扫描叶", 0.7),
                          ("RAIN_溪底卵石", None, 0)):
        m = bpy.data.materials.get(name)
        if m and stem:
            add_nr(m, stem, s)
    m = bpy.data.materials.get("RAIN_溪底卵石")
    if m:
        nt = m.node_tree
        sp = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(img_node(nt, "料_卵石_rough.jpg", True).outputs["Color"], sp.inputs[0])
        nt.links.new(sp.outputs[1], nt.nodes.get("Principled BSDF").inputs["Roughness"])
    m = bpy.data.materials.get("RAIN_植物墙")
    if m:                                   # 网页里烘过的房间关实时灯：墙面带一点自发光
        nt = m.node_tree
        bs = nt.nodes.get("Principled BSDF")
        tx = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image.name.startswith("植物墙_亮."))
        nt.links.new(tx.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 0.10


def strip_nr():
    """手机档：法线和粗糙度图不带。"""
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        bs = m.node_tree.nodes.get("Principled BSDF")
        if bs is None:
            continue
        for sock in ("Normal", "Roughness"):
            for lk in list(bs.inputs[sock].links):
                if m.name.startswith("RAIN_"):
                    m.node_tree.links.remove(lk)
                    if sock == "Roughness":
                        bs.inputs[sock].default_value = 0.7


# ----------------------------------------------------------------------------- 玻璃块号、可扇的翅膀
def pane_uv(o):
    """每块玻璃在 UV 里写块号：glb 里读到 u = 列号 + 格内 0~1，v = 行号 + 格内 0~1，向下取整就是哪一块。"""
    me = o.data
    uv = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UVMap")

    def cell(v, lines):
        for k in range(len(lines) - 1):
            if v < lines[k + 1]:
                return k
        return len(lines) - 2
    for p in me.polygons:
        c = p.center
        i, j = cell(c.x, XL), cell(c.y, YL)
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            a = min(max((co.x - XL[i]) / (XL[i + 1] - XL[i]), 0.002), 0.998)
            b = min(max((co.y - YL[j]) / (YL[j + 1] - YL[j]), 0.002), 0.998)
            uv.data[li].uv = (i + a, 1.0 - (j + b))


def wing_tags(o, zh, up):
    kit.tag(o, room=ROOM, level="F2", label_zh=zh, x_skipray=True, float_ok=True, x_flap_axis="z", x_flap_up=up)


def flap_split(o, coll):
    """把带骨骼的素材定住姿势，拆成 身体 + 翅左 + 翅右。翅膀节点的原点在翅根；头朝本地 -Y，左翅在 +X。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    loc, yaw = o.location.copy(), o.rotation_euler.z
    inv = (Matrix.Translation(loc) @ Matrix.Rotation(yaw, 4, "Z")).inverted()
    tree = [o] + list(o.children_recursive)
    parts, mats = [], []
    for m in tree:
        if m.type != "MESH":
            continue
        me = bpy.data.meshes.new_from_object(m.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        T = inv @ m.matrix_world
        me.transform(T)
        if T.determinant() < 0:
            me.flip_normals()
        parts.append((me, [g.name for g in m.vertex_groups]))
    ext = lambda me, k: (min(v.co[k] for v in me.vertices), max(v.co[k] for v in me.vertices))
    wide = lambda k: max(max(abs(v.co[k]) for v in me.vertices) for me, _ in parts)
    if not any(n for _, n in parts):
        # 没骨骼的素材：翅膀若长在前后轴上（整片一只、分在两侧），先把它转到左右轴；原来的头朝 +X，转成头朝 -Y
        sides = lambda k: (any(ext(me, k)[0] > -0.1 * wide(k) for me, _ in parts), any(ext(me, k)[1] < 0.1 * wide(k) for me, _ in parts))
        if not all(sides(0)) and all(sides(1)):
            turn = Matrix.Rotation(-math.pi / 2, 4, "Z")
            for me, _ in parts:
                me.transform(turn)
            yaw += math.pi / 2
    span = wide(0)
    cats_all = []
    for me, names in parts:
        wing = [False] * len(me.vertices)
        if names:
            for i, v in enumerate(me.vertices):
                if v.groups:
                    g = max(v.groups, key=lambda g: g.weight)
                    wing[i] = g.group < len(names) and "wing" in names[g.group].lower()
        else:
            lo, hi_ = ext(me, 0)
            if lo > -0.1 * span or hi_ < 0.1 * span:              # 整片都在一侧的，就是一只翅膀
                wing = [True] * len(me.vertices)
        cats_all.append(["body" if sum(wing[i] for i in p.vertices) * 2 < len(p.vertices) else ("L" if p.center.x > 0 else "R")
                         for p in me.polygons])
    if not any("body" in c for c in cats_all):                     # 整只都绑在翅膀骨头上：中线附近算身子
        for (me, _), c in zip(parts, cats_all):
            for p in me.polygons:
                if abs(p.center.x) < 0.075 * span:
                    c[p.index] = "body"
    out = {k: bmesh.new() for k in ("body", "L", "R")}
    for (me, names), cats in zip(parts, cats_all):
        remap = []
        for ms in me.materials:
            if ms not in mats:
                mats.append(ms)
            remap.append(mats.index(ms))
        for p in me.polygons:
            p.material_index = remap[p.material_index] if p.material_index < len(remap) else 0
        for cat, bucket in out.items():
            tmp = me.copy()
            bm = bmesh.new()
            bm.from_mesh(tmp)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if cats[f.index] != cat], context="FACES")
            bm.to_mesh(tmp)
            bm.free()
            if tmp.polygons:
                bucket.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        bpy.data.meshes.remove(me)
    name = o.name
    props = {k: o[k] for k in o.keys()}
    for x in reversed(tree):
        bpy.data.objects.remove(x, do_unlink=True)

    def finish_mesh(bm, nm):
        me = bpy.data.meshes.new(nm)
        for ms in mats:
            me.materials.append(ms)
        bm.to_mesh(me)
        bm.free()
        return me
    body = bpy.data.objects.new(name, finish_mesh(out["body"], name))
    coll.objects.link(body)
    body.location = loc
    body.rotation_euler = (0, 0, yaw)
    for k, v in props.items():
        body[k] = v
    body["float_ok"] = True
    body["x_wings"] = "翅左,翅右"
    count = {"body": len(body.data.polygons)}
    for cat, side, up in (("L", "翅左", 1), ("R", "翅右", -1)):
        me = finish_mesh(out[cat], name + "_" + side)
        count[side] = len(me.polygons)
        if not me.polygons:
            bpy.data.meshes.remove(me)
            continue
        near = sorted(me.vertices, key=lambda v: abs(v.co.x))[:max(3, len(me.vertices) // 12)]
        pivot = sum((v.co.copy() for v in near), Vector()) / len(near)
        me.transform(Matrix.Translation(-pivot))
        w = bpy.data.objects.new(name + "_" + side, me)
        coll.objects.link(w)
        w.parent = body
        w.location = pivot
        wing_tags(w, "翅膀（%s）" % side[1], up)
    note("拆翅膀 %s：面数 %s" % (name, count))
    return body


# ----------------------------------------------------------------------------- v4 景箱
def build_box(coll, posts):
    use(coll)
    init_mounds()
    dark = paint("#2E4A1E", 0.92, "景箱内壁_苔绿防水板")
    tray = kit.extrude_polygon(HOLE, TRAY0, TRAY1, paint("#2A2014", 0.95, "景箱底_种植土"), "RAIN_景箱_防水底板")
    kit.tag(tray, role="floor", room=ROOM, level="F2", label_zh="景箱防水底板（不锈钢衬槽，下有一层吊顶）")
    wall = kit.extrude_polygon(HOLE, TRAY1, FR_BOT - 0.02, dark, "RAIN_景箱_侧壁", holes=[BOXIN])
    kit.tag(wall, role="wall", room=ROOM, level="F2", label_zh="景箱侧壁（苔绿防水板，排风口在北壁）")
    vent = MB()
    for (x0, y0, x1, y1) in ((-18.6, 24.53, -17.6, 24.55), (-14.6, 24.53, -13.6, 24.55), (-12.47, 17.0, -12.45, 18.0)):
        vent.box(x0, y0, 3.95, x1, y1, 4.12, 0)
    vo = vent.obj("RAIN_景箱_排风口", [paint("#3A3D40", 0.5, "排风格栅", metallic=0.5)])
    kit.tag(vo, role="wall_mounted", room=ROOM, level="F2", label_zh="景箱排风除湿口")
    # 花床地形：顶点色（苔绿深浅、泥土、溪底沙石）
    fm = flora_mats()
    g = F.Geo()
    step = 0.19
    xs = [-23.55 + step * k for k in range(int((23.55 - 12.45) / step) + 1)] + [-12.45]
    ys = [13.45 + step * k for k in range(int((24.55 - 13.45) / step) + 1)] + [24.55]
    xs = sorted(set([round(v, 4) for v in xs] + [-20.05]))
    ys = sorted(set([round(v, 4) for v in ys] + [21.05]))
    rng = random.Random(3)
    vid = {}

    def col_at(x, y):
        ds = dist_stream(x, y)
        if ds < 0.30:
            base = F.mix(F.lin("#C9B27A"), F.lin("#8F7B55"), min(1.0, abs(vnoise(x, y, 4.0, 2)) * 1.6))
        else:
            n1 = vnoise(x, y, 1.1, 1)
            n2 = vnoise(x, y, 3.7, 5)
            base = F.mix(F.lin("#2F6B1F"), F.lin("#63A22A"), min(1.0, max(0.0, 0.5 + n1 * 0.9)))
            if n2 > 0.30:
                base = F.mix(base, F.lin("#9DC43B"), min(1.0, (n2 - 0.30) * 3))
            if ds < 0.55:
                base = F.mix(base, F.lin("#4A3520"), 0.5)
        return F.mix(base, F.lin("#1F3A14"), rng.random() * 0.25)

    def V(i, j):
        if (i, j) not in vid:
            x, y = xs[i], ys[j]
            jx = vnoise(x, y, 9.0, 8) * 0.03
            vid[(i, j)] = g.vert((x, y, ground_h(x, y) + jx), col_at(x, y))
        return vid[(i, j)]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if (-23.55 <= cx <= -12.45 and 13.45 <= cy <= 21.05) or (-20.05 <= cx <= -12.45 and 21.05 <= cy <= 24.55):
                g.face((V(i, j), V(i + 1, j), V(i + 1, j + 1), V(i, j + 1)))
    edge = {}
    for f in list(g.f):
        for k in range(len(f)):
            e = (f[k], f[(k + 1) % len(f)])
            edge[e] = True
    low = {}

    def L(i):
        if i not in low:
            x, y, _ = g.v[i]
            low[i] = g.vert((x, y, TRAY1), F.lin("#2A2014"))
        return low[i]
    for (a, b) in list(edge):
        if (b, a) not in edge:
            g.face((b, a, L(a), L(b)))
    ter = mesh_obj("RAIN_景箱地形", g, [fm[0]], coll, "景箱苔藓花床（种植土 + 苔藓）", role="floor", room=ROOM, level="F2")
    ter.data.materials.append(pebble_bed_mat())
    uvl = ter.data.uv_layers.new(name="UVMap")
    for p in ter.data.polygons:
        for li in p.loop_indices:
            co = ter.data.vertices[ter.data.loops[li].vertex_index].co
            uvl.data[li].uv = (co.x / 0.62, co.y / 0.62)
        if p.center.z > TRAY1 + 0.3 and p.normal.z > 0.4 and dist_stream(p.center.x, p.center.y) < 0.40:
            p.material_index = 1
    # 小溪水面（清浅蓝绿）+ 小潭
    water = stream_mat()
    pts = [p for p in catmull(STREAM, 6)]
    vs, fs = [], []
    for k, p in enumerate(pts):
        a = pts[max(0, k - 1)]
        b = pts[min(len(pts) - 1, k + 1)]
        t = (b - a).normalized()
        nrm = Vector((-t.y, t.x))
        w = 0.20 + 0.14 * min(1.0, k / 10) + 0.04 * math.sin(k * 0.7)
        z = WATER_Z
        dsrc = math.hypot(p.x + 23.1, p.y - 20.85)
        if dsrc < 0.9:
            z = WATER_Z + 0.20 * (1 - ss(0.1, 0.9, dsrc)) + 0.01
        vs += [(p.x + nrm.x * w, p.y + nrm.y * w, z), (p.x - nrm.x * w, p.y - nrm.y * w, z)]
        if k:
            fs.append((2 * k - 2, 2 * k - 1, 2 * k + 1, 2 * k))
    wm = bpy.data.meshes.new("RAIN_小溪水")
    wm.from_pydata(vs, [], fs)
    wm.materials.append(water)
    wo = bpy.data.objects.new("RAIN_小溪水", wm)
    coll.objects.link(wo)
    kit.uv_world_box(wo)
    kit.tag(wo, role="water", anim="water", web_role="water", room=ROOM, level="F2",
            label_zh="景箱小溪（低压水泵循环，源头接西北塔瀑布水池）", x_skipray=True)
    pool = kit.polygon_floor(plan.circle_polygon(POOL_C, POOL_R + 0.02, 28), WATER_Z, 0.005, water, "RAIN_小溪水潭")
    kit.tag(pool, role="water", anim="water", web_role="water", room=ROOM, level="F2", label_zh="小溪尽头的小水潭",
            x_skipray=True)
    bpy.context.view_layer.update()
    # 石头：4 种形状链接复制（贴图石头 + 溪边卵石）
    rm = [rock_mesh(s) for s in (3, 5, 8, 13)]
    rmat = mat.get("岩石_青苔")
    src = []
    for k, me in enumerate(rm):
        me.materials.append(rmat)
        o = bpy.data.objects.new("RAIN_石_原型%d" % k, me)
        coll.objects.link(o)
        kit.uv_world_box(o, "box")
        src.append(o)
    rocks = [  # x, y, 半径 x/y/z, 转角
        (-23.15, 20.80, 0.34, 0.30, 0.26, 10), (-22.75, 20.95, 0.26, 0.22, 0.20, 70), (-23.25, 20.35, 0.24, 0.22, 0.16, 140),
        (-22.55, 20.55, 0.16, 0.14, 0.10, 200), (-22.20, 20.05, 0.18, 0.15, 0.10, 30), (-21.10, 19.20, 0.20, 0.17, 0.12, 80),
        (-20.10, 20.20, 0.22, 0.18, 0.13, 120), (-18.90, 19.40, 0.18, 0.15, 0.11, 15), (-17.30, 20.85, 0.24, 0.20, 0.15, 260),
        (-16.75, 19.85, 0.16, 0.14, 0.10, 330), (-16.40, 18.65, 0.26, 0.21, 0.16, 45), (-15.30, 17.75, 0.20, 0.17, 0.12, 95),
        (-14.80, 16.00, 0.17, 0.15, 0.10, 170), (-13.95, 15.25, 0.22, 0.19, 0.12, 220), (-12.85, 14.95, 0.24, 0.20, 0.14, 300),
        (-13.85, 13.90, 0.20, 0.17, 0.11, 10), (-20.45, 14.25, 0.30, 0.25, 0.18, 60), (-17.80, 23.60, 0.32, 0.27, 0.19, 140),
        (-14.20, 22.30, 0.26, 0.22, 0.15, 200), (-22.80, 16.60, 0.28, 0.24, 0.17, 280), (-19.00, 17.30, 0.17, 0.15, 0.10, 330),
    ]
    out = []
    for k, (x, y, rx, ry, rz, a) in enumerate(rocks):
        o = kit.dup(src[k % 4], (x, y, -30.0), a, (rx, ry, rz), "RAIN_石_%02d" % (k + 1), coll)
        out.append(o)
        ROCKXY.append((x, y, max(rx, ry)))
    for o in src:
        o.location = (-18.0, 18.0, -50)
    bpy.context.view_layer.update()
    for o in out:
        settle(o, sink=0.008)
    for o in src:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in out:
        kit.tag(o, room=ROOM, level="F2", label_zh="青苔石")
    # 溪底和岸边小卵石（深浅不一，一个网格）+ 岸上青苔团
    bm_ = bmesh.new()
    bmesh.ops.create_icosphere(bm_, subdivisions=1, radius=1.0)
    bm_.verts.ensure_lookup_table()
    ico_v = [v.co.copy() for v in bm_.verts]
    ico_f = [[v.index for v in f.verts] for f in bm_.faces]
    bm_.free()
    g = F.Geo()
    rp = random.Random(64)
    spl = catmull(STREAM, 14)
    cols = ("#D8D0BC", "#A89C86", "#7D756A", "#565A57", "#B98F63", "#8C9A8A", "#E8E4D8", "#6F5A45")
    n_pb = 0
    for i in range(0, len(spl) - 1):
        p, q = spl[i], spl[i + 1]
        t = (q - p).normalized()
        nrm = Vector((-t.y, t.x))
        w0 = 0.20 + 0.14 * min(1.0, i / 22)
        for k in range(5):
            u = rp.uniform(-1.0, 1.0) * (w0 + 0.10)
            x, y = p.x + nrm.x * u + rp.uniform(-0.03, 0.03), p.y + nrm.y * u + rp.uniform(-0.03, 0.03)
            if not in_box(x, y, 0.05):
                continue
            edge = abs(u) > w0 - 0.04
            r = rp.uniform(0.035, 0.070) if edge else rp.uniform(0.016, 0.042)
            col = F.lin(cols[rp.randrange(len(cols))])
            sx, sy, sz = r * rp.uniform(0.9, 1.35), r * rp.uniform(0.7, 1.0), r * rp.uniform(0.40, 0.62)
            a = rp.uniform(0, 6.283)
            ca, sa = math.cos(a), math.sin(a)
            z = ground_h(x, y) + sz * 0.35
            base = len(g.v)
            for v in ico_v:
                lx, ly = v.x * sx, v.y * sy
                g.vert((x + lx * ca - ly * sa, y + lx * sa + ly * ca, z + v.z * sz), F.mix(col, F.lin("#FFFFFF"), 0.16 * max(0, v.z)))
            for f in ico_f:
                g.face(tuple(base + j for j in f))
            n_pb += 1
    mesh_obj("RAIN_溪边卵石", g, [fm[0]], coll, "溪底和岸边的小卵石", room=ROOM, level="F2", x_skipray=True, float_ok=True)
    # 浮叶、浮花（飘在溪面上，用扫描叶）
    g = HF.GeoU()
    rl = random.Random(66)
    spl = catmull(STREAM, 10)
    for i in range(4, len(spl) - 2, 4):
        p = spl[i]
        if math.hypot(p.x + 23.1, p.y - 20.85) < 1.0:
            continue
        x, y = p.x + rl.uniform(-0.12, 0.12), p.y + rl.uniform(-0.12, 0.12)
        r = rl.uniform(0.05, 0.085)
        HF.leaf(g, (x - r, y, WATER_Z + 0.012), rl.uniform(-0.4, 0.4), 0.0, r * 2.1, r * 1.8, (F.GREEN_L, F.GREEN_M)[i % 2],
                droop=0.0, fold=0.05, tip="heart", notch=0.2, ruffle=0.004, nu=5, nv=6)
        if rl.random() < 0.5:
            fc = F.lin(("#FF5FA8", "#FFFFFF", "#FFC800")[rl.randrange(3)])
            for k in range(8):
                HF.blade(g, (x + 0.02, y, WATER_Z + 0.022), F.fwd(k * 0.7854, 0.45), F.side(k * 0.7854), 0.05, 0.028, "point", cup=0.4,
                         curl=-0.2, nu=2, nv=4, col=HF.petal_col(F.lin("#FFD040"), fc, fc))
    mesh_obj("RAIN_溪面浮叶", g, [fm[0], fm[0], scan_mat()], coll, "溪面浮叶和浮花", room=ROOM, level="F2", x_skipray=True, float_ok=True)
    # 岸边青苔团
    g = F.Geo()
    rm_ = random.Random(67)
    for i in range(0, len(spl) - 1):
        p, q = spl[i], spl[i + 1]
        t = (q - p).normalized()
        nrm = Vector((-t.y, t.x))
        for sg in (-1, 1):
            if rm_.random() < 0.35:
                continue
            w = 0.24 + 0.14 * min(1.0, i / 16) + rm_.uniform(0.04, 0.12)
            x, y = p.x + nrm.x * w * sg, p.y + nrm.y * w * sg
            if not in_box(x, y, 0.14):
                continue
            r = rm_.uniform(0.05, 0.11)
            HF.blob(g, (x, y, ground_h(x, y)), r, F.lin("#2C5A14"), F.mix(F.lin("#6FA828"), F.lin("#A8D048"), rm_.random()), 6, 3, squash=0.55)
    mesh_obj("RAIN_溪岸青苔", g, [fm[0]], coll, "溪岸青苔", room=ROOM, level="F2", x_skipray=True, float_ok=True)
    bpy.context.view_layer.update()
    # 枯枝和倒木
    wood = paint("#5A4A3B", 0.88, "枯枝_灰褐")
    branches = {}
    defs = {
        "变色龙枝": ([(-22.05, 15.25, None), (-21.75, 15.60, 4.66), (-21.25, 16.05, 4.73), (-20.70, 16.55, 4.74), (-20.30, 16.75, 4.70)], 0.035),
        "巨嘴鸟枝": ([(-19.25, 14.25, None), (-19.05, 14.60, 4.52), (-18.65, 15.10, 4.56), (-18.05, 15.55, 4.56), (-17.35, 15.85, 4.55)], 0.04),
        "倒木": ([(-16.85, 19.05, None), (-16.25, 19.20, None), (-15.55, 19.42, None), (-15.05, 19.60, None)], 0.11),
    }
    for nm, (path, r) in defs.items():
        p3 = []
        for (x, y, z) in path:
            gg = ground_h(x, y)
            p3.append((x, y, (gg + r * 0.55) if z is None else z))
        prof = [(r * math.cos(2 * math.pi * k / 10), r * math.sin(2 * math.pi * k / 10)) for k in range(10)]
        o = kit.sweep(catmull([Vector(p) for p in p3], 4), prof, mat=wood, name="RAIN_" + nm)
        kit.tag(o, room=ROOM, level="F2", label_zh=nm if nm != "倒木" else "长青苔的倒木", float_ok=True,
                x_note="一端插进土里（悬空检查跳过）", x_skipray=True)
        branches[nm] = [Vector(p) for p in p3]
    note("景箱 v4：花床抬到 %.2f、小溪水面 %.2f、石头 %d 块、溪边卵石一圈、枯枝 2、倒木 1" % (TER0, WATER_Z, len(out)))
    return branches


# ----------------------------------------------------------------------------- v4 花海
PROTOS = {}


def proto(key, lod=0, web=False):
    k = (key, "细")
    if k not in PROTOS:
        me, _h = HF.build(key, flora_mats(False), scan_mat(), name="RAIN_花原型_%s_0" % key)
        zmax = max(v.co.z for v in me.vertices)
        PROTOS[k] = (me, zmax)
    return PROTOS[k]


def inst(name, me, coll, loc, scale=1.0, rot_z=0.0, quat=None):
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    o.location = loc
    o.scale = (scale, scale, scale)
    if quat is not None:
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = quat
    else:
        o.rotation_euler = (0, 0, rot_z)
    o["float_ok"] = True
    return o


PATCH_KINDS = ["hib_red", "orc_white", "ant_pink", "bird", "cal_pink", "daisy_y", "orc_pink", "brom_red", "hib_orange",
               "mush_red", "daisy_w", "orc_violet", "heli", "ant_red", "cal_white", "hib_pink", "brom_pink", "glow_cyan",
               "mush_orange", "glow_pink"]


def patch_seeds():
    rng = random.Random(17)
    seeds = []
    x = -23.2
    while x < -12.4:
        y = 13.7
        while y < 24.6:
            px, py = x + rng.uniform(-0.55, 0.55), y + rng.uniform(-0.55, 0.55)
            seeds.append((px, py))
            y += 1.75
        x += 1.75
    order = []
    k = 0
    for i in range(len(seeds)):
        order.append(PATCH_KINDS[(k * 7) % len(PATCH_KINDS)])
        k += 1
    return [(sx, sy, kd) for (sx, sy), kd in zip(seeds, order)]


def in_box(x, y, m=0.0):
    a = -23.55 + m <= x <= -12.45 - m and 13.45 + m <= y <= 21.05 - m
    b = -20.05 + m <= x <= -12.45 - m and 13.45 + m <= y <= 24.55 - m
    return a or b


def build_box_plants(coll, hi, posts):
    """花海：花头顶到玻璃下 3~15 cm；按色块成片；小溪和小动物周围留空。"""
    use(coll)
    rng = random.Random(21)
    seeds = patch_seeds()
    FILL = ["ground", "ground", "ground", "fern", "monstera"]
    s0 = 0.222
    pts = []
    row = 0
    y = 13.45 + 0.14
    while y < 24.55 - 0.10:
        x = -23.55 + 0.14 + (s0 / 2 if row % 2 else 0)
        while x < -12.45 - 0.10:
            px, py = x + rng.uniform(-0.08, 0.08), y + rng.uniform(-0.08, 0.08)
            if in_box(px, py, 0.10):
                pts.append((px, py))
            x += s0
        y += s0 * 0.87
        row += 1
    n = 0
    stat = {}
    for (x, y) in pts:
        # 躲开钢梁：花头落在梁里就看不见了，挪到梁边 0.13 m
        for lines, axis in ((XL, 0), (YL, 1)):
            v = x if axis == 0 else y
            g0 = min(lines, key=lambda t: abs(t - v))
            if abs(v - g0) < 0.12:
                v = g0 + (0.125 if v >= g0 else -0.125)
                if axis == 0:
                    x = v
                else:
                    y = v
        if not in_box(x, y, 0.06):
            continue
        ds = dist_stream(x, y)
        if ds < 0.27:
            continue
        if any(math.hypot(x - a, y - b) < r for a, b, r in CLEAR):
            continue
        near = sorted(seeds, key=lambda s: (s[0] - x) ** 2 + (s[1] - y) ** 2)[:2]
        r = rng.random()
        if r < 0.66:
            kind = near[0][2]
        elif r < 0.76:
            kind = near[1][2]
        else:
            kind = FILL[rng.randrange(len(FILL))]
        d_edge = min(x + 23.55, -12.45 - x, y - 13.45, 24.55 - y, (x + 20.05) if y > 21.05 else 9, (21.05 - y) if x < -20.05 else 9)
        if d_edge < 0.34 and kind in ("fern", "monstera"):
            kind = "ground"
        me, zmax = proto(kind)
        ztop = 4.845 + 0.045 * vnoise(x, y, 0.85, 4) + rng.uniform(-0.018, 0.022)
        if kind in ("ground", "fern", "monstera", "mush_red", "mush_orange"):
            ztop -= 0.042
        if kind in ("bird", "heli", "orc_white", "orc_pink", "orc_violet"):
            ztop += 0.025
        if ds < 0.65:
            ztop -= 0.12 * (1 - (ds - 0.28) / 0.37)
        sc = rng.uniform(0.92, 1.18)
        if n % 3 == 1:
            ztop -= rng.uniform(0.03, 0.08)          # 高低错开，看得出层次
        ztop = min(ztop, 4.884)
        ix = max(min(x, -12.45 - 0.2), -23.55 + 0.2)
        iy = min(max(y, 13.45 + 0.2), 24.55 - 0.2)
        inst("RAIN_花_%s_%04d" % (kind, n), me, coll, (ix, iy, ztop - zmax * sc), sc, rng.uniform(0, 6.283))
        stat[kind] = stat.get(kind, 0) + 1
        n += 1
    # 靠壁一圈：蕨、龟背竹、常春藤样的叶子沿侧壁探出来
    nwall = 0
    edges = [((-23.55, 13.45), (-23.55, 21.05), (1, 0)), ((-20.05, 21.05), (-20.05, 24.55), (1, 0)),
             ((-23.55, 21.05), (-20.05, 21.05), (0, -1)), ((-20.05, 24.55), (-12.45, 24.55), (0, -1)),
             ((-12.45, 24.55), (-12.45, 13.45), (-1, 0)), ((-12.45, 13.45), (-23.55, 13.45), (0, 1))]
    for (p0, p1, nl) in edges:
        p0, p1 = Vector(p0), Vector(p1)
        L = (p1 - p0).length
        d = (p1 - p0).normalized()
        a = 0.2
        while a < L - 0.15:
            p = p0 + d * a
            axis = Vector((nl[0] * 0.55, nl[1] * 0.55, 0.83)).normalized()
            q = Vector((0, 0, 1)).rotation_difference(axis) @ Quaternion((0, 0, 1), rng.uniform(0, 6.283))
            kind = ("fern", "monstera", "fern", "ground", "cal_pink", "daisy_w")[rng.randrange(6)]
            me, zmax = proto(kind)
            sc = rng.uniform(0.9, 1.15)
            z = 4.55 + rng.uniform(-0.04, 0.08)
            if in_box(p.x + nl[0] * 0.1, p.y + nl[1] * 0.1, 0.02) and dist_stream(p.x, p.y) > 0.3 and \
                    not any(math.hypot(p.x - cx, p.y - cy) < r for cx, cy, r in CLEAR):
                inst("RAIN_壁叶_%s_%04d" % (kind, nwall), me, coll, (p.x + nl[0] * 0.10, p.y + nl[1] * 0.10, z), sc, 0, q)
                nwall += 1
            a += 0.30
    # 苔藓土包 10 个（保留名字）：垫在大花下
    for i, (x, y) in enumerate([(-22.6, 14.3), (-18.4, 22.9), (-13.4, 20.6), (-21.4, 17.9), (-15.0, 23.7),
                                (-17.6, 16.9), (-13.2, 17.6), (-19.5, 23.9), (-23.0, 18.9), (-16.0, 14.2)]):
        gz = ground_h(x, y)
        m = kit.lathe([(0, 0), (0.30, 0), (0.24, 0.07), (0.12, 0.12), (0, 0.13)], 14, (x, y, gz - 0.008), None, "苔藓",
                      "RAIN_苔藓土包", coll)
        kit.tag(m, room=ROOM, level="F2", label_zh="苔藓土包", x_skipray=True, float_ok=True)
    # 保留名字的凤梨：青蛙藏在旁边
    me, zmax = proto("brom_red")
    o = inst("RAIN_凤梨_01", me.copy(), coll, (-20.55, 14.75, 4.80 - zmax), 1.15, 0.4)
    kit.tag(o, room=ROOM, level="F2", label_zh="凤梨", x_skipray=True, x_kind="plant")
    note("花海 v4：花丛 %d 丛（桌面）、靠壁叶 %d 丛；种类 %s" % (n, nwall, "、".join("%s×%d" % (F.KINDS[k][2], v) for k, v in sorted(stat.items(), key=lambda kv: -kv[1]))))
    carpet_and_fringe(coll, False)
    return {"web": n + nwall, "hi": 0}


def carpet_and_fringe(coll, mobile):
    """钢梁两侧垂下来的真叶小枝；溪岸两边垂进水里的叶子。（名字沿用旧函数名；手机版由 to_web 处理。）"""
    if mobile:
        return
    rng = random.Random(63)
    hw = FR_W / 2
    me, zmax = proto("sprig")
    n = [0]

    def fringe(p0, p1, nl):
        p0, p1 = Vector(p0), Vector(p1)
        L = (p1 - p0).length
        d = (p1 - p0).normalized()
        a = rng.uniform(0, 0.3)
        while a < L:
            q = p0 + d * a + nl * (hw + 0.002)
            if in_box(q.x + nl.x * 0.12, q.y + nl.y * 0.12, 0.0):
                sc = rng.uniform(1.05, 1.34)
                z = GB - rng.uniform(0.018, 0.075)
                inst("RAIN_梁叶_sprig_%04d" % n[0], me, coll, (q.x, q.y, z - zmax * sc), sc,
                     math.atan2(nl.y, nl.x) + rng.uniform(-0.28, 0.28))
                n[0] += 1
            a += 0.50 * rng.uniform(0.7, 1.3)

    def span_x(x):
        return (13.35, 24.65) if x >= NOTCH_X - 1e-6 else (13.35, NOTCH_Y)

    def span_y(y):
        return (-23.65, -12.35) if y <= NOTCH_Y + 1e-6 else (NOTCH_X, -12.35)
    for x in XL:
        y0, y1 = span_x(x)
        cx = x + hw if abs(x - XL[0]) < 1e-6 else (x - hw if abs(x - XL[-1]) < 1e-6 else x)
        for sg in (-1, 1):
            if XL[0] + 0.1 < cx + sg * 0.1 < XL[-1] - 0.1:
                fringe((cx, y0 + 0.08), (cx, y1 - 0.08), Vector((sg, 0)))
    for y in YL:
        x0, x1 = span_y(y)
        cy = y + hw if abs(y - YL[0]) < 1e-6 else (y - hw if abs(y - YL[-1]) < 1e-6 else y)
        for sg in (-1, 1):
            if YL[0] + 0.1 < cy + sg * 0.1 < YL[-1] - 0.1:
                fringe((x0 + 0.08, cy), (x1 - 0.08, cy), Vector((0, sg)))
    # 溪岸垂进水里的叶子
    spl = catmull(STREAM, 8)
    nb = 0
    for i in range(1, len(spl) - 1, 2):
        p, q = spl[i], spl[i + 1]
        t = (q - p).normalized()
        nrm = Vector((-t.y, t.x))
        for sg in (-1, 1):
            if rng.random() < 0.45:
                continue
            w = 0.24 + 0.14 * min(1.0, i / 13)
            x, y = p.x + nrm.x * w * sg, p.y + nrm.y * w * sg
            if not in_box(x, y, 0.16):
                continue
            sc = rng.uniform(1.15, 1.6)
            z = max(ground_h(x, y) + 0.09, WATER_Z + 0.11)
            inst("RAIN_梁叶_sprig_b%03d" % nb, me, coll, (x, y, z - zmax * sc), sc,
                 math.atan2(-nrm.y * sg, -nrm.x * sg) + rng.uniform(-0.4, 0.4))
            nb += 1
    note("梁边垂叶小枝 %d 枝、溪岸垂叶 %d 枝（真叶贴图）" % (n[0], nb))


# ----------------------------------------------------------------------------- v4 小动物
def mesh_top(me):
    return max(v.co.z for v in me.vertices)


def build_animals(coll, branches):
    use(coll)
    bpy.context.view_layer.update()
    made = []
    rmesh = rock_mesh(31)
    rmesh.materials.append(mat.get("岩石_青苔"))
    rz_max = max(v.co.z for v in rmesh.vertices)

    def perch_rock(x, y, top, k):
        o = bpy.data.objects.new("RAIN_歇脚石_%02d" % k, rmesh)
        coll.objects.link(o)
        sz = 0.11
        o.location = (x, y, top - rz_max * sz + 0.004)
        o.scale = (0.17, 0.15, sz)
        o.rotation_euler = (0, 0, k * 1.1)
        kit.tag(o, room=ROOM, level="F2", label_zh="歇脚青苔石", x_skipray=True, float_ok=True)
        # 石下的土柱（花叶挡着，不露空）
        zg = ground_h(x, y)
        if top - 0.1 > zg:
            g = F.Geo()
            F.stick(g, (x, y, zg - 0.008), (x, y, top - 0.09), 0.09, F.lin("#3B5A24"), 8, r1=0.11)
            mesh_obj("RAIN_歇脚土墩_%02d" % k, g, [flora_mats()[0]], coll, "苔藓土墩", room=ROOM, level="F2", x_skipray=True, float_ok=True)

    for n, (key, zh, sp, L, where, yaw, how) in enumerate(ANIMALS):
        num = n + 1
        src = import_animal(key, L, 2400)
        hgt = mesh_top(src.data)
        nm = "RAIN_动物_%02d_%s" % (num, zh)
        if how == "枝":
            pts = catmull(branches[where[0]], 4)
            i = int(where[1] * (len(pts) - 1))
            p, q = pts[i], pts[min(len(pts) - 1, i + 1)]
            d = (q - p)
            yaw = math.degrees(math.atan2(d.y, d.x)) - 90
            z = p.z + (0.035 if where[0] == "变色龙枝" else 0.04) - 0.01
            z = min(z, 4.888 - hgt)
            o = kit.dup(src, (p.x, p.y, z), yaw, 1.0, nm, coll, linked=False)
            kit.tag(o, float_ok=True, x_note="抓在枯枝上")
        elif how == "壁":
            x, y = where
            o = kit.dup(src, (x - 0.005, y, 4.68), None, 1.0, nm, coll, linked=False)
            xs = [v.co.x for v in src.data.vertices]
            ys = [v.co.y for v in src.data.vertices]
            spin = 0.0 if (max(xs) - min(xs)) >= (max(ys) - min(ys)) else -math.pi / 2
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = Quaternion((0, 1, 0), -math.pi / 2) @ Quaternion((0, 0, 1), spin)
            kit.tag(o, role="wall_mounted", x_note="肚皮贴在景箱东壁上，头朝上")
        else:
            x, y, top = PERCH[num]
            top = min(top, 4.884 - hgt)
            o = kit.dup(src, (x, y, top), yaw, 1.0, nm, coll, linked=False)
            kit.tag(o, x_skipray=True, float_ok=True)
            perch_rock(x, y, top, num)
        kit.tag(o, room=ROOM, level="F2", label_zh=zh, species=sp, clickable=True, x_hide_seek=True, x_skipray=True)
        made.append(o)
    pts = catmull(branches["巨嘴鸟枝"], 4)
    p = pts[int(0.3 * (len(pts) - 1))]
    b = kit.place("bird_redstart", (p.x, p.y, min(p.z + 0.035, 4.74)), 60, 1.0, coll, "RAIN_动物_10_小鸟")
    kit.tag(b, room=ROOM, level="F2", label_zh="橙尾小鸟", species="bird", anim="bird", clickable=True, x_hide_seek=True)
    b = flap_split(b, coll)
    for k, (aid, zh, loc, rot) in enumerate([("butterfly_monarch", "蓝蝴蝶", (-16.6, 22.6, 4.74), 40),
                                              ("butterfly_b", "橙色帝王蝶", (-21.9, 18.9, 4.74), 200)]):
        o = kit.place(aid, loc, rot, 1.3, coll, "RAIN_动物_%02d_%s" % (11 + k, zh))
        kit.tag(o, room=ROOM, level="F2", label_zh=zh, species="butterfly", anim="butterfly", clickable=True,
                x_hide_seek=True, float_ok=True)
        o = flap_split(o, coll)
        made.append(o)
    made.append(b)
    note("小动物 %d 只（10 种），各有歇脚点，周围花丛让开：%s" % (len(made), "、".join(sorted(set(o.get("label_zh", "") for o in made)))))
    return made


# ----------------------------------------------------------------------------- v4 墙上立体植物
def wall_foliage(p0, p1, z0, z1, holes, rng, coll, tag, step=0.40, thick=1.0):
    """植物墙前面伸出来的立体叶子：有厚有薄（按噪声），叶尖朝房间 + 微微朝上，伸出 0.15~0.40 m。holes=[(a0,a1,z0,z1)]。"""
    d = Vector((p1[0] - p0[0], p1[1] - p0[1], 0))
    L = d.length
    d.normalize()
    nl = Vector((-d.y, d.x, 0))
    n = 0
    a = 0.22
    col = 0
    while a < L - 0.20:
        z = z0 + 0.25 + (step / 2 if col % 2 else 0)
        while z < z1 - 0.10:
            aa, zz = a + rng.uniform(-0.09, 0.09), z + rng.uniform(-0.09, 0.09)
            if any(h[0] - 0.22 <= aa <= h[1] + 0.22 and h[2] - 0.22 <= zz <= h[3] + 0.22 for h in holes):
                z += step
                continue
            nz = vnoise(aa + p0[0], zz + p0[1], 1.05, 11)
            if nz < -0.22 and rng.random() < 0.8:       # 薄处：露出贴面
                z += step
                continue
            zn = vnoise(aa * 1.7 + p0[1], zz * 1.3, 0.9, 23)
            if zn > 0.28:
                kind = ("orc_white", "orc_pink", "orc_violet", "ant_red", "brom_red", "heli")[rng.randrange(6)]
            else:
                kind = ("fern", "fern", "monstera", "monstera", "ground", "cal_white")[rng.randrange(6)]
            me, zmax = proto(kind)
            sc = min(1.3, max(0.7, 0.95 + nz * 0.9 + rng.uniform(-0.12, 0.12))) * thick
            if rng.random() < 0.13:
                kind, sc = ("monstera", "fern", "monstera")[rng.randrange(3)], sc * 1.55
                me, zmax = proto(kind)
            axis = (nl * 0.78 + Vector((0, 0, 0.62))).normalized()
            q = Vector((0, 0, 1)).rotation_difference(axis) @ Quaternion((0, 0, 1), rng.uniform(0, 6.283))
            pos = Vector((p0[0], p0[1], 0)) + d * aa + nl * (0.02 + rng.uniform(0.0, 0.12) * max(0.0, nz + 0.3) + (0.09 if sc > 1.2 else 0.0))
            inst("RAIN_墙叶_%s_%s_%04d" % (kind, tag, n), me, coll, (pos.x, pos.y, zz), sc, 0, q)
            n += 1
            z += step
        a += step * 0.95
        col += 1
    return n


def build_room_walls(coll, hi):
    rng = random.Random(33)
    z0, z1 = 5.10, 8.60
    segs = [  # p0, p1（左侧 = 房间）, 洞（沿墙 a0,a1,z0,z1）
        ("东", (-12.125, 13.20), (-12.125, 24.65), []),
        ("北1", (-12.80, 24.675), (-12.80, 24.675), []),
        ("北2", (-14.70, 24.675), (-17.30, 24.675), []),
        ("北3", (-19.20, 24.675), (-20.40, 24.675), []),
        ("西1", (-23.675, 21.30), (-23.675, 20.33), []),
        ("西2", (-23.675, 18.42), (-23.675, 16.08), []),
        ("西3", (-23.675, 14.17), (-23.675, 13.20), []),
        ("塔侧", (-20.375, 24.60), (-20.375, 21.55), []),
    ]
    n = 0
    for nm, p0, p1, holes in segs:
        if math.dist(p0, p1) < 0.5:
            continue
        green_panel(p0, p1, z0, z1, [], "RAIN_植物墙_" + nm, ROOM, coll)
        n += wall_foliage(p0, p1, z0, z1 + 0.05, holes, rng, coll, nm, step=0.37)
    note("雨林房植物墙 7 段 + 立体叶丛 %d 丛（有厚有薄，伸出墙面 0.15~0.40 m）" % n)
    return 0


# ----------------------------------------------------------------------------- v4 大树、树冠、藤蔓、鹦鹉、蝴蝶
def tube(path, radii, col_fn, sides=8, g=None):
    """沿折线的圆管（半径逐点给），顶点色。"""
    g = g or F.Geo()
    rings = []
    for i, (p, r) in enumerate(zip(path, radii)):
        p = Vector(p)
        t = (Vector(path[min(i + 1, len(path) - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
        a = t.orthogonal().normalized()
        if rings:
            a = (prev_a - t * prev_a.dot(t)).normalized()
        prev_a = a
        b = t.cross(a).normalized()
        ring = []
        for k in range(sides):
            an = 2 * math.pi * k / sides
            q = p + (a * math.cos(an) + b * math.sin(an)) * r * (1 + 0.16 * vnoise(p.z * 3 + k * 1.7, p.x + p.y, 1.3, 9))
            ring.append(g.vert(q, col_fn(q, k)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            g.face((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    return g


TREE = (-12.12, 23.15)


def bark_col(q, k):
    c = F.mix(F.lin("#5B3F2A"), F.lin("#8A6A48"), max(0.0, min(1.0, 0.5 + vnoise(q.z * 5, k * 1.3, 1.0, 3))))
    m = vnoise(q.x * 4 + q.z, q.y * 4, 1.0, 7)
    if m > 0.15 and q.z < 6.8:
        c = F.mix(c, F.lin("#4C7D22"), min(1.0, (m - 0.15) * 2.5))
    return c


def build_canopy(coll):
    use(coll)
    rng = random.Random(81)
    tx, ty = TREE
    fm = flora_mats()
    # 主干：扁圆的老树贴着东墙长（只占玻璃外那条 25 cm 实板），纵向板棱 + 青苔，上头分出大枝
    def bark2(q, k):
        c = F.mix(F.lin("#6E4E30"), F.lin("#B28C5C"), max(0.0, min(1.0, 0.5 + 1.3 * vnoise(k * 1.7, q.z * 2.2, 1.0, 3))))
        mm = vnoise(q.y * 4.5, q.z * 2.8, 1.0, 7)
        if mm > 0.10:
            c = F.mix(c, F.lin("#5FA02C"), min(0.85, (mm - 0.10) * 3))
        return c
    g = F.Geo()
    prof_ = [(FZ - 0.01, 0.225, 0.54), (FZ + 0.16, 0.220, 0.47), (FZ + 0.45, 0.205, 0.40), (5.95, 0.190, 0.35), (6.45, 0.185, 0.33),
             (6.90, 0.200, 0.36), (7.30, 0.205, 0.40), (7.65, 0.170, 0.30)]
    ns = 36
    rings = []
    for j, (z, ax, ay) in enumerate(prof_):
        ring = []
        for k in range(ns):
            a = 2 * math.pi * k / ns
            rg = 1.0 + 0.17 * math.cos(9 * a + z * 1.6) + 0.07 * vnoise(k * 0.9, z * 3.0, 1.0, 9)
            x = min(-12.004, max(-12.348, tx + ax * math.cos(a) * rg))
            y = ty + ay * math.sin(a) * rg + 0.05 * math.sin(z * 2.1)
            ring.append(g.vert((x, y, z), bark2(Vector((x, y, z)), k)))
        rings.append(ring)
    for j in range(len(rings) - 1):
        for k in range(ns):
            k2 = (k + 1) % ns
            g.face((rings[j][k], rings[j][k2], rings[j + 1][k2], rings[j + 1][k]))
    # 板根：沿墙根往南北两边爬，顶边一路斜下去，站不住
    for x0, dy, hgt in ((-12.14, 0.74, 1.10), (-12.23, 0.64, 0.72), (-12.31, 0.52, 0.45), (-12.14, -1.50, 1.00), (-12.23, -1.15, 0.62),
                         (-12.31, -0.75, 0.40)):
        nseg = 8
        rows = []
        for i in range(nseg + 1):
            t = i / nseg
            y = ty + (0.30 if dy > 0 else -0.30) + (dy - (0.30 if dy > 0 else -0.30)) * t
            top = FZ + hgt * (1 - t) ** 1.7 + 0.02
            th = 0.032 * (1 - t * 0.6)
            xx = x0 + 0.014 * math.sin(t * 7 + x0 * 9)
            base = Vector((xx, y, FZ))
            rows.append((g.vert((max(-12.348, xx - th * 1.5), y, FZ - 0.01), bark2(base, 1)), g.vert((max(-12.34, xx - th * 0.5), y, top), F.lin("#A8845A")),
                         g.vert((xx + th * 0.5, y, top), F.lin("#8A6A48")), g.vert((xx + th * 1.5, y, FZ - 0.01), bark2(base, 4))))
        for i in range(nseg):
            p, q = rows[i], rows[i + 1]
            for k in range(3):
                g.face((p[k], q[k], q[k + 1], p[k + 1]))
    mesh_obj("RAIN_大树_树干和板根", g, [fm[0]], coll, "雨林大树（板根、长青苔的老树干）", room=ROOM, level="F2", collide=True)
    cb = kit.box((0.34, 1.05, 2.05), (-12.175, ty, FZ), 0, paint("#6E4E30", 0.9, "树干碰撞"), "RAIN_大树_碰撞盒", anchor="bottom")
    kit.tag(cb, room=ROOM, level="F2", role="collider", float_ok=True)
    cb.hide_render = True
    # 大枝（全部在 7.05 m 以上，离地 2.1 m 以上）
    br = [
        [(tx - 0.10, ty, 7.10), (tx - 0.75, ty - 0.10, 7.75), (tx - 1.70, ty - 0.55, 8.10), (tx - 2.90, ty - 0.80, 8.45)],
        [(tx - 0.10, ty + 0.1, 7.20), (tx - 0.55, ty + 0.55, 7.80), (tx - 1.30, ty + 0.60, 8.15), (tx - 2.60, ty + 0.50, 8.40)],
        [(tx - 0.10, ty - 0.1, 7.15), (tx - 0.60, ty - 0.90, 7.70), (tx - 1.00, ty - 1.90, 8.05), (tx - 1.60, ty - 3.10, 8.40)],
        [(tx - 0.12, ty, 7.40), (tx - 0.45, ty - 0.15, 8.00), (tx - 0.90, ty - 0.20, 8.40), (tx - 1.40, ty - 0.20, 8.70)],
        [(tx - 0.75, ty - 0.10, 7.75), (tx - 1.55, ty + 0.25, 7.65), (tx - 2.20, ty + 0.35, 7.72)],
    ]
    g = F.Geo()
    for path in br:
        pp = catmull([Vector(p) for p in path], 4)
        rr = [0.125 * (1 - 0.75 * i / (len(pp) - 1)) for i in range(len(pp))]
        tube(pp, rr, bark2, 7, g)
    mesh_obj("RAIN_大树_枝条", g, [fm[0]], coll, "大树枝条", role="hanging", room=ROOM, level="F2")
    # 树冠叶团：枝头和吊顶下
    n = 0
    cl = []
    for path in br:
        pp = catmull([Vector(p) for p in path], 4)
        for i in range(4, len(pp), 2):
            cl.append(pp[i] + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0.05, 0.3))))
    for _ in range(46):
        r = 3.6 * math.sqrt(rng.random())
        a = rng.uniform(math.pi, 1.5 * math.pi)
        cl.append(Vector((tx + r * math.cos(a), ty + r * math.sin(a), 8.42 + rng.uniform(-0.12, 0.10))))
    for _ in range(34):                                    # 沿东墙、北墙顶上一圈
        if rng.random() < 0.55:
            cl.append(Vector((-12.45 - rng.uniform(0, 0.55), rng.uniform(13.6, 23.0), 8.45 + rng.uniform(-0.2, 0.1))))
        else:
            cl.append(Vector((rng.uniform(-23.3, -14.0), 24.3 - rng.uniform(0, 0.5), 8.45 + rng.uniform(-0.2, 0.1))))
    for _ in range(12):
        cl.append(Vector((-23.4 + rng.uniform(0, 0.5), rng.uniform(13.5, 21.0), 8.45 + rng.uniform(-0.2, 0.1))))
    for _ in range(62):                                    # 树角垂下来的一层
        r = 2.4 * math.sqrt(rng.random())
        a = rng.uniform(math.pi, 1.5 * math.pi)
        cl.append(Vector((tx + r * math.cos(a), ty + r * math.sin(a), rng.uniform(7.55, 8.30))))
    for _ in range(56):                                    # 东北半边吊顶下连成片
        cl.append(Vector((rng.uniform(-18.5, -12.4), rng.uniform(18.5, 24.4), 8.50 + rng.uniform(-0.18, 0.08))))
    for _ in range(90):                                    # 大树冠：以树干西边为心
        r = math.sqrt(rng.random())
        a = rng.uniform(0, 6.283)
        cl.append(Vector((-13.55 + 1.65 * r * math.cos(a), 22.55 + 1.9 * r * math.sin(a), 7.95 + rng.uniform(-0.45, 0.45) * (1 - r * 0.4))))
    me, zmax = proto("canopy")
    for p in cl:
        sc = rng.uniform(1.25, 1.9)
        x = min(p.x, -12.15 - 0.2 * sc)
        y = min(p.y, 24.65 - 0.2 * sc)
        z = max(7.2, min(p.z, 8.72 - zmax * sc))
        spin = rng.uniform(0, 6.283)
        # 树叶离低窗（窗台 0.5）至少 1 m
        if any(math.dist((x, y, z), (min(max(x, a0), a1), min(max(y, b0), b1), min(z, 8.45))) < 1.05 + 0.45 * sc
               for a0, a1, b0, b1 in ((-14.55, -12.95, 25.0, 25.0), (-24.0, -24.0, 18.575, 20.175), (-24.0, -24.0, 14.325, 15.925))):
            continue
        inst("RAIN_冠_canopy_%03d" % n, me, coll, (x, y, z), sc, spin)
        n += 1
    # 藤蔓：从树冠垂到半空再挂回吊顶（连叶子和垂梢在内，最低点离地 2.2 m 以上，够不着）
    vine_col = lambda q, k: F.mix(F.lin("#54431F"), F.lin("#5E8A2E"), max(0.0, min(1.0, 0.5 + 1.4 * vnoise(q.x * 3, q.y * 3 + q.z, 1.0, 2))))
    vines = [((-12.6, 23.0, 8.70), (-16.5, 21.0, 8.70), 1.45), ((-13.4, 23.6, 8.70), (-18.6, 23.4, 8.70), 1.25),
             ((-12.5, 20.6, 8.70), (-15.2, 16.4, 8.70), 1.55), ((-16.8, 22.0, 8.70), (-21.6, 18.0, 8.70), 1.30),
             ((-22.8, 21.0, 8.70), (-20.2, 14.0, 8.70), 1.40)]
    g = F.Geo()
    leaves = []
    for a0, a1, sag in vines:
        a0, a1 = Vector(a0), Vector(a1)
        path = []
        for i in range(17):
            t = i / 16
            p = a0.lerp(a1, t)
            p.z -= min(sag, 0.93) * 4 * t * (1 - t) * (1.0 + 0.12 * math.sin(t * 9))
            p.z = max(p.z, 7.66)
            path.append(p)
        tube(path, [0.022] * len(path), vine_col, 5, g)
        for i in range(1, 16):
            leaves.append((path[i], i))
        for i in (5, 11):
            tube([path[i], path[i] + Vector((0, 0, -0.18)), path[i] + Vector((0.03, 0.02, -0.33))], [0.008] * 3, vine_col, 3, g)
            leaves.append((path[i] + Vector((0.02, 0.01, -0.27)), i))
    for p, i in leaves:
        for k in range(3):
            az = rng.uniform(0, 6.283)
            F.blade(g, p, az, rng.uniform(-1.0, 0.1), rng.uniform(0.11, 0.17), 0.075,
                    F.mix(F.GREEN_M, F.GREEN_Y, rng.random()), F.GREEN_D, droop=0.4, seg=1, w0=0.8)
    mesh_obj("RAIN_藤蔓", g, [fm[0]], coll, "垂藤（离地 2 米以上）", role="hanging", room=ROOM, level="F2")
    # 吊着的兰花球、空气凤梨
    hang_pts = [(-14.6, 21.9, 7.45, "orc_pink"), (-18.3, 22.9, 7.35, "orc_violet"), (-13.6, 18.8, 7.55, "brom_red"),
                (-19.2, 19.9, 7.55, "orc_white"), (-22.6, 16.8, 7.40, "orc_pink"), (-21.4, 15.0, 7.60, "brom_pink"),
                (-16.6, 23.4, 7.65, "brom_red"), (-13.1, 15.8, 7.35, "orc_violet")]
    g = F.Geo()
    for i, (x, y, z, kind) in enumerate(hang_pts):
        F.stick(g, (x, y, z + 0.08), (x, y, CEIL), 0.004, F.lin("#8C7A50"), 3)
        for j in range(6):
            zz = -0.11 + j * 0.044
            r0 = math.sqrt(max(0.0, 0.0121 - zz * zz))
            zz1 = zz + 0.044
            r1 = math.sqrt(max(0.0, 0.0121 - zz1 * zz1))
            F.stick(g, (x, y, z + zz), (x, y, z + zz1), max(r0, 0.01), F.mix(F.lin("#3E6B1E"), F.lin("#6E5A30"), rng.random()), 8,
                    r1=max(r1, 0.01))
        me, zmax = proto(kind)
        inst("RAIN_吊花_%s_%02d" % (kind, i), me, coll, (x, y, z + 0.02), 0.95, rng.uniform(0, 6.283))
    mesh_obj("RAIN_吊花球", g, [fm[0]], coll, "吊着的苔玉球", role="hanging", room=ROOM, level="F2")
    # 金刚鹦鹉 3 只（站在枝上、藤上）
    parrot("RAIN_鹦鹉_01_红金刚", (tx - 1.55, ty + 0.25, 7.70), 200, coll, "scarlet", "红金刚鹦鹉")
    parrot("RAIN_鹦鹉_02_蓝黄金刚", (tx - 0.60, ty - 0.90, 7.74), 245, coll, "blue", "蓝黄金刚鹦鹉")
    parrot("RAIN_鹦鹉_03_绿金刚", (tx - 1.70, ty - 0.55, 8.17), 185, coll, "green", "绿金刚鹦鹉")
    # 蝴蝶：空中 16 只，每只单独一个节点，翅左、翅右各一个子节点（原点在翅根，网页来扇）
    hub = bpy.data.objects.new("RAIN_空中蝴蝶", None)
    coll.objects.link(hub)
    hub.location = (-18.0, 19.0, 6.8)
    kit.tag(hub, role="hanging", label_zh="飞着的蝴蝶", room=ROOM, level="F2", float_ok=True)
    cols = ["#1E7BFF", "#FF8A00", "#FFD000", "#E83AC8", "#2FD6E0", "#FF4520"]
    spots = [(-14.0, 21.8, 6.9), (-13.3, 20.2, 7.5), (-15.6, 23.4, 6.5), (-17.2, 21.0, 7.2), (-18.8, 18.0, 6.3),
             (-16.0, 17.2, 7.3), (-20.8, 17.5, 6.8), (-22.4, 19.8, 7.4), (-21.0, 15.2, 6.2), (-14.8, 15.4, 6.6),
             (-12.8, 17.6, 6.1), (-19.6, 23.2, 6.7), (-23.0, 23.6, 6.6), (-24.6, 26.0, 7.0), (-13.0, 22.8, 5.9), (-17.0, 14.6, 7.6)]
    dark = F.lin("#1A1208")
    ahead = Vector((0, -1, 0))
    outline = [(0.02, 0.0), (0.075, 0.035), (0.080, 0.085), (0.035, 0.092), (0.0, 0.03), (-0.045, 0.065), (-0.07, 0.035), (-0.02, 0.004)]
    for i, spot in enumerate(spots):
        col = F.lin(cols[i % len(cols)])
        yaw = rng.uniform(0, 6.283)
        g = F.Geo()
        F.stick(g, (0, 0.035, 0), (0, -0.035, 0), 0.006, dark, 4)
        nm = "RAIN_空中蝴蝶_%02d" % (i + 1)
        body = mesh_obj(nm, g, [fm[0]], coll, "飞着的蝴蝶", role="hanging", room=ROOM, level="F2", float_ok=True)
        body.parent = hub
        body.location = Vector(spot) - hub.location
        body.rotation_euler = (0, 0, yaw + math.pi / 2)
        body["x_wings"] = "翅左,翅右"
        for side, sg in (("翅左", 1), ("翅右", -1)):
            gw = F.Geo()
            w = Vector((sg, 0, 0.55)).normalized()
            F.fan(gw, w * 0.004, ahead, w, outline, dark, col, lift=0.0)
            wo = mesh_obj(nm + "_" + side, gw, [fm[0]], coll)
            wo.parent = body
            wing_tags(wo, "翅膀（%s）" % side[1], sg)
    note("大树：板根 4 片、枝 5 根；树冠叶团 %d；垂藤 5 条；吊花球 8；金刚鹦鹉 3；空中蝴蝶 16" % n)


def parrot(name, foot, yaw_deg, coll, kind, zh):
    """金刚鹦鹉（低面数）：foot = 脚踩的点。身体直立微前倾、长尾下垂。"""
    pal = dict(scarlet=("#D81B10", "#FFC400", "#1747D1", "#C9140C"), blue=("#1565D8", "#FFC400", "#0E3FA0", "#1565D8"),
               green=("#2FA03A", "#7FCC3A", "#1C6FD0", "#D43A1A"))[kind]
    body_c, breast_c, wing_c, tail_c = (F.lin(c) for c in pal)
    if kind == "scarlet":
        breast_c = F.lin("#E2301C")
    g = F.Geo()
    wings = {}

    def ell(c, rx, ry, rz, col_fn, nu=10, nv=7):
        rows = []
        for j in range(nv + 1):
            th = -math.pi / 2 + math.pi * j / nv
            row = []
            for i in range(nu):
                ph = 2 * math.pi * i / nu
                p = Vector((c[0] + rx * math.cos(th) * math.cos(ph), c[1] + ry * math.cos(th) * math.sin(ph), c[2] + rz * math.sin(th)))
                row.append(g.vert(p, col_fn(p)))
            rows.append(row)
        for j in range(nv):
            for i in range(nu):
                i2 = (i + 1) % nu
                g.face((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]))

    # 局部坐标：+X 朝前
    ell((0.02, 0, 0.14), 0.075, 0.068, 0.115, lambda p: breast_c if p.x > 0.045 else body_c)
    ell((0.06, 0, 0.275), 0.055, 0.050, 0.052, lambda p: body_c)
    for sg in (-1, 1):
        ell((0.092, sg * 0.028, 0.285), 0.022, 0.022, 0.022, lambda p: F.lin("#F4EFE6"), 7, 4)
        ell((0.108, sg * 0.040, 0.290), 0.008, 0.008, 0.008, lambda p: F.lin("#141008"), 6, 3)
        # 翅膀
        rows = [((0.04, sg * 0.068, 0.20), (-0.03, sg * 0.066, 0.19), wing_c if kind != "scarlet" else body_c),
                ((0.02, sg * 0.082, 0.13), (-0.08, sg * 0.070, 0.12), breast_c if kind == "scarlet" else wing_c),
                ((-0.04, sg * 0.070, 0.05), (-0.13, sg * 0.050, 0.04), wing_c),
                ((-0.14, sg * 0.030, -0.05), (-0.16, sg * 0.022, -0.04), wing_c)]
        pivot = Vector((0.005, sg * 0.068, 0.195))
        gw = F.Geo()
        ids = [(gw.vert(Vector(a) - pivot, c), gw.vert(Vector(b) - pivot, c)) for a, b, c in rows]
        for i in range(len(ids) - 1):
            gw.face((ids[i][0], ids[i][1], ids[i + 1][1], ids[i + 1][0]))
        wings["翅左" if sg > 0 else "翅右"] = (gw, pivot, sg)
        F.stick(g, (0.03, sg * 0.028, 0.05), (0.035, sg * 0.028, 0.0), 0.009, F.lin("#4A4740"), 4)
        F.stick(g, (0.01, sg * 0.028, 0.006), (0.065, sg * 0.032, -0.008), 0.008, F.lin("#4A4740"), 4)
    # 弯钩嘴
    F.stick(g, (0.098, 0, 0.275), (0.145, 0, 0.262), 0.026, F.lin("#EFE3CC"), 6, r1=0.016)
    F.stick(g, (0.145, 0, 0.262), (0.150, 0, 0.222), 0.016, F.lin("#2A2620"), 6, r1=0.002)
    F.stick(g, (0.095, 0, 0.245), (0.130, 0, 0.232), 0.014, F.lin("#2A2620"), 5, r1=0.006)
    # 长尾（三根）
    for off, L, c in ((0.0, 0.42, tail_c), (0.022, 0.34, wing_c), (-0.022, 0.34, wing_c)):
        a = Vector((-0.045, off, 0.06))
        b = a + Vector((-0.13, off * 0.8, -L * 0.93))
        m = a.lerp(b, 0.45) + Vector((-0.015, 0, 0))
        i0 = g.vert(a + Vector((0, 0.022, 0)), c)
        i1 = g.vert(a - Vector((0, 0.022, 0)), c)
        i2 = g.vert(m - Vector((0, 0.020, 0)), c)
        i3 = g.vert(m + Vector((0, 0.020, 0)), c)
        i4 = g.vert(b, F.mix(c, F.lin("#101050"), 0.3))
        g.face((i0, i1, i2, i3))
        g.face((i3, i2, i4))
    turn = lambda p: (p[1], -p[0], p[2])
    g.v = [turn(p) for p in g.v]
    o = mesh_obj(name, g, [flora_mats()[0]], coll, zh, role="hanging", room=ROOM, level="F2", clickable=True, species="parrot")
    o.location = foot
    o.rotation_euler = (0, 0, math.radians(yaw_deg + 90))
    o.scale = (1.15, 1.15, 1.15)
    o["x_wings"] = "翅左,翅右"
    for side, (gw, pivot, sg) in wings.items():
        gw.v = [turn(p) for p in gw.v]
        wo = mesh_obj(name + "_" + side, gw, [flora_mats()[0]], coll)
        wo.parent = o
        wo.location = turn(pivot)
        wing_tags(wo, "翅膀（%s）" % side[1], sg)
    return o


from mathutils import Matrix   # noqa: E402

# ----------------------------------------------------------------------------- v4 瀑布塔
def water_mat():
    return tex_mat("RAIN_瀑布水", "瀑布水纹.png", 0.12, 0.30, alpha=True)


def rock_wall(a, b, nl, coll, rng):
    """自然岩壁：比瀑布墙段宽一点，台阶状岩层；返回每个高度处的突出量函数。"""
    d = (b - a).normalized()
    L = (b - a).length
    mid = (a + b) / 2
    zb, zt = FZ, 8.58
    br_ = random.Random(71)
    BOULDERS = []
    for k in range(46):
        BOULDERS.append((br_.uniform(-0.75, 0.75), br_.uniform(5.0, 8.4), br_.uniform(0.09, 0.22), br_.uniform(0.04, 0.11)))

    def depth(u, z):
        h = 0.10 + 0.07 * vnoise(u * 2.6, z * 1.7, 1.0, 13) + 0.05 * vnoise(u * 7.0, z * 6.0, 1.0, 17)
        for lz, amp in ((6.30, 0.14), (7.30, 0.12)):
            # 台阶：台面以下突出（石台），台面以上收回
            if z < lz:
                h += amp * max(0.0, 1.0 - (lz - z) / 0.55)
        h += 0.06 * max(0.0, 1 - (z - FZ) / 0.9)
        for bu, bz, br, ba in BOULDERS:
            q = ((u - bu) / br) ** 2 + ((z - bz) / (br * 0.75)) ** 2
            if q < 1:
                h += ba * math.sqrt(1 - q)
        return max(0.03, min(0.42, h))
    nu, nv = 34, 82
    hw = L / 2 + 0.11
    g = bmesh.new()
    vid = []
    for j in range(nv + 1):
        z = zb + (zt - zb) * j / nv
        row = []
        for i in range(nu + 1):
            u = -hw + 2 * hw * i / nu
            dep = depth(u, z)
            edge = min(1.0, (hw - abs(u)) / 0.14)
            dep = 0.02 + dep * (0.25 + 0.75 * edge)
            p = mid + d * u + nl * dep
            row.append(g.verts.new((p.x, p.y, z + 0.018 * vnoise(u * 5, z * 5, 1.0, 19))))
        vid.append(row)
    for j in range(nv):
        for i in range(nu):
            g.faces.new((vid[j][i], vid[j][i + 1], vid[j + 1][i + 1], vid[j + 1][i]))
    bmesh.ops.recalc_face_normals(g, faces=g.faces)
    me = bpy.data.meshes.new("RAIN_瀑布_岩壁")
    g.to_mesh(me)
    g.free()
    me.materials.append(mat.get("岩石_青苔"))
    me.materials.append(mat.get("苔藓"))
    for p in me.polygons:
        c = p.center
        if p.normal.z > 0.34 or vnoise(c.x * 3.1 + c.y * 2.3, c.z * 2.6, 1.0, 31) > 0.36:
            p.material_index = 1
    o = bpy.data.objects.new("RAIN_瀑布_青苔石壁", me)
    coll.objects.link(o)
    kit.uv_world_box(o, "box")
    kit.tag(o, role="wall_mounted", room=TOWER, level="F2", label_zh="瀑布后的青苔岩壁（天然石台）")
    return depth


def build_tower(coll, hi):
    use(coll)
    rng = random.Random(44)
    C = Vector((-24.0, 25.0))
    z0, z1 = 5.05, 8.60
    n_f = 0
    fall = None
    for w in tower_walls():
        p0, p1 = Vector(w["p0"]), Vector(w["p1"])
        d = (p1 - p0).normalized()
        nl = Vector((-d.y, d.x))
        if (C - (p0 + p1) / 2).dot(nl) < 0:
            p0, p1 = p1, p0
            d = -d
            nl = Vector((-d.y, d.x))
        off = w["thickness"] / 2 + 0.026
        tan = math.tan(math.radians(11.25))
        a = p0 + nl * off + d * (off * tan + 0.004)
        b = p1 + nl * off - d * (off * tan + 0.004)
        L = (b - a).length
        ops, holes = [], []
        for op in plan.openings(wall_id=w["id"]):
            ops.append(dict(offset=L / 2, width=1.0, height=2.4, sill_wall=(5.85 - 0.1) - z0))
            holes.append((L / 2 - 0.5, L / 2 + 0.5, 5.75, 8.15))
        if w["id"] == "WF2_081":
            fall = (a, b, nl)
            continue
        green_panel(tuple(a), tuple(b), z0, z1, ops, "RAIN_塔植物墙_" + w["id"], TOWER, coll)
        n_f += wall_foliage(tuple(a), tuple(b), z0, z1 + 0.05, holes, rng, coll, "t" + w["id"][-3:], step=0.40, thick=0.9)
    green_panel((-20.625, 21.75), (-20.625, 24.85), z0, z1, [], "RAIN_塔植物墙_东直墙", TOWER, coll)
    n_f += wall_foliage((-20.625, 21.75), (-20.625, 24.85), z0, z1 + 0.05, [], rng, coll, "te", step=0.43)
    use(coll)
    a, b, nl = fall
    d = (b - a).normalized()
    mid = (a + b) / 2
    ang = math.degrees(math.atan2(d.y, d.x))
    depth = rock_wall(a, b, nl, coll, rng)
    _d = depth
    lip = kit.box((1.15, 0.36, 0.10), (mid.x + nl.x * 0.22, mid.y + nl.y * 0.22, 8.22), ang, "岩石_青苔", "RAIN_瀑布_出水石唇",
                  anchor="bottom")
    kit.bevel(lip, 0.03, 2)
    kit.tag(lip, role="wall_mounted", room=TOWER, level="F2", label_zh="瀑布出水石唇（暗管供水）")
    # 水帘：几股从石唇落到石台，再从石台落进池里
    wmat = water_mat()
    vs, fs, uvs = [], [], []
    rng = random.Random(55)

    def ribbon(path, w0, w1):
        base = len(vs)
        n = len(path)
        arc = 0.0
        for k, (u, out, z) in enumerate(path):
            wid = w0 + (w1 - w0) * k / (n - 1)
            if k:
                arc += math.dist(path[k - 1], path[k])
            for s in (-1, 1):
                p = mid + nl * out + d * (u + s * wid / 2)
                vs.append((p.x, p.y, z))
                uvs.append(((u + s * wid / 2 + 0.50) / 1.00, -arc / 1.6))
            if k:
                i = base + 2 * k
                fs.append((i - 2, i - 1, i + 1, i))

    u = -0.46
    c = 0
    while u < 0.45:
        wid = rng.uniform(0.07, 0.14)
        uu = u + wid / 2
        lay = 0.006 * (c % 3)
        if c % 5 == 3:                        # 隔几股留一道缝，露出石头
            u += wid * 0.8
            c += 1
            continue
        path = []
        prev = 0.40
        for k in range(27):
            t = k / 26
            z = 8.24 - (8.24 - 5.29) * t
            um = uu + 0.022 * vnoise(uu * 9, z * 3.0, 1.0, 41) * (1 + t)
            want = 0.02 + depth(max(-0.62, min(0.62, um)), z) + 0.028 + lay
            out = max(want, prev - 0.022) if k else max(0.40 + lay, want)
            prev = out
            path.append((um, min(0.74, out), z))
        ribbon(path, wid, wid * rng.uniform(1.05, 1.35))
        u += wid + rng.uniform(-0.012, 0.030)
        c += 1
    me = bpy.data.meshes.new("RAIN_瀑布水帘")
    me.from_pydata(vs, [], fs)
    me.materials.append(wmat)
    uvl = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        uvl.data[lp.index].uv = uvs[lp.vertex_index]
    # 水花：石台上两排、池面一圈
    fm_ = bpy.data.materials.get("RAIN_水花") or bpy.data.materials.new("RAIN_水花")
    fm_.use_nodes = True
    bs_ = fm_.node_tree.nodes.get("Principled BSDF")
    bs_.inputs["Base Color"].default_value = (0.86, 0.96, 1.0, 1)
    bs_.inputs["Emission Color"].default_value = (0.86, 0.96, 1.0, 1)
    bs_.inputs["Emission Strength"].default_value = 0.08
    bs_.inputs["Roughness"].default_value = 0.6
    bm_ = bmesh.new()
    rf = random.Random(57)
    for zz, cnt, o0, o1, sp in ((7.31, 7, None, None, 0.40), (6.31, 8, None, None, 0.42), (5.31, 30, 0.42, 0.78, 0.44)):
        for k in range(cnt):
            uu = rf.uniform(-sp, sp)
            if o0 is None:
                o = 0.02 + depth(uu, zz - 0.02) + rf.uniform(0.01, 0.09)
                o = max(o, 0.40)
            else:
                o = rf.uniform(o0, o1)
            p = mid + d * uu + nl * o
            r = rf.uniform(0.014, 0.034)
            mtx = Matrix.Translation((p.x, p.y, zz + r * 0.2)) @ Matrix.Diagonal((r, r, r * 0.55, 1))
            bmesh.ops.create_icosphere(bm_, subdivisions=1, radius=1.0, matrix=mtx)
    fme = bpy.data.meshes.new("RAIN_瀑布_水花")
    bm_.to_mesh(fme)
    bm_.free()
    fme.materials.append(fm_)
    fo = bpy.data.objects.new("RAIN_瀑布_水花", fme)
    coll.objects.link(fo)
    kit.tag(fo, room=TOWER, level="F2", label_zh="瀑布水花", float_ok=True, x_skipray=True)
    wf = bpy.data.objects.new("RAIN_瀑布水帘", me)
    coll.objects.link(wf)
    kit.tag(wf, role="water", anim="water", room=TOWER, level="F2", label_zh="小瀑布（落差约 2.9 m，循环水泵）")
    # 岩壁上长的蕨、苔、凤梨
    rk = random.Random(58)
    n_r = 0
    L = (b - a).length
    for lz, cnt, us in ((8.50, 10, 0.70), (8.05, 7, 0.74), (7.34, 9, 0.72), (6.90, 7, 0.74), (6.34, 9, 0.72), (5.95, 6, 0.76), (5.55, 8, 0.76),
                        (7.75, 6, 0.74), (6.65, 6, 0.74)):
        for k in range(cnt):
            if k % 2 == 0:
                uu = -rk.uniform(0.40, 0.76)
            else:
                uu = rk.uniform(0.40, 0.76)
            if lz > 8.0:
                uu = -0.6 + 1.2 * k / max(1, cnt - 1)
            zz = lz + rk.uniform(-0.1, 0.06)
            kind = ("fern", "fern", "ground", "brom_red", "monstera", "orc_white")[rk.randrange(6)]
            me, zmax = proto(kind)
            sc = rk.uniform(0.55, 1.15)
            axis = Vector((nl.x * 0.7, nl.y * 0.7, 0.72)).normalized()
            q = Vector((0, 0, 1)).rotation_difference(axis) @ Quaternion((0, 0, 1), rk.uniform(0, 6.283))
            out = depth(max(-L / 2, min(L / 2, uu)), zz) - 0.02
            p = mid + d * uu + nl * max(0.02, out)
            inst("RAIN_岩叶_%s_%03d" % (kind, n_r), me, coll, (p.x, p.y, zz), sc, 0, q)
            n_r += 1
    # 水池：D 形石砌池 + 浅水卵石（积水 ≤0.05，和上一版一样）
    mid = mid + nl * 0.05
    outer = [tuple(mid + d * (0.58 * math.cos(math.pi * k / 16)) + nl * (0.95 * math.sin(math.pi * k / 16))) for k in range(17)]
    inner = [tuple(mid + d * (0.46 * math.cos(math.pi * k / 16)) + nl * (0.02 + 0.80 * math.sin(math.pi * k / 16)))
             for k in range(17)]
    rim = kit.extrude_polygon(outer, FZ, 5.42, "岩石_青苔", "RAIN_瀑布水池_池壁", holes=[inner])
    kit.tag(rim, room=TOWER, level="F2", label_zh="瀑布水池（青苔石砌，池水经地面下暗管流进景箱小溪）", collide=True)
    bot = kit.extrude_polygon(inner, FZ, FZ + 0.06, "岩石_青苔", "RAIN_瀑布水池_池底")
    kit.tag(bot, role="floor", room=TOWER, level="F2", label_zh="水池池底")
    pw = kit.polygon_floor(inner, 5.30, 0.005, "水_鱼池", "RAIN_瀑布水池_水面")
    kit.tag(pw, role="water", anim="water", web_role="water", room=TOWER, level="F2",
            label_zh="瀑布浅水卵石池水面（格栅上积水 ≤5 cm）")
    GRATE = 5.25
    gr = kit.extrude_polygon(inner, GRATE - 0.025, GRATE, paint("#5F6366", 0.45, "不锈钢格栅", metallic=1.0),
                             "RAIN_瀑布水池_不锈钢格栅")
    kit.tag(gr, role="floor", room=TOWER, level="F2", collide=True,
            label_zh="不锈钢格栅（水面下 5 cm，上铺卵石；下面是水泵，要工具才拆得开）")
    rngp = random.Random(91)
    pts = []
    tries = 0
    while len(pts) < 40 and tries < 4000:
        tries += 1
        u, v = rngp.uniform(-0.42, 0.42), rngp.uniform(0.05, 0.78)
        if (u / 0.43) ** 2 + ((v - 0.02) / 0.78) ** 2 > 0.92:
            continue
        r = rngp.uniform(0.045, 0.075)
        if any(math.hypot(u - a_, v - b_) < (r + c_) * 0.95 for a_, b_, c_ in pts):
            continue
        pts.append((u, v, r))
    rngq = random.Random(92)
    PEB["z0"] = GRATE - 0.002
    PEB["list"] = []
    for u, v, r in pts:
        p = mid + d * u + nl * v
        sx, sy, sz = r * rngp.uniform(1.0, 1.35), r * rngp.uniform(0.8, 1.0), r * rngp.uniform(0.45, 0.6)
        rot = rngp.uniform(0, 6.283)
        PEB["list"].append((p.x, p.y, rot, sx, sy, sz, rngq.uniform(0, 50), rngq.uniform(-0.16, 0.16), rngq.randrange(4)))
    base = mat.get("岩石")
    hi_mats = [tint_mat(base, "卵石_岩石_%s" % nm, col) for nm, col in PEB_TINT]
    pm = pebble_mesh("RAIN_瀑布水池_卵石", 3, 0.16, hi_mats)
    pb = bpy.data.objects.new("RAIN_瀑布水池_卵石", pm)
    coll.objects.link(pb)
    kit.uv_world_box(pb, "box")
    kit.tag(pb, room=TOWER, level="F2", label_zh="池里卵石（铺在格栅上，水帘落在卵石上）")
    rm = rock_mesh(21)
    rm.materials.append(mat.get("岩石_青苔"))
    for k, (u, v, s) in enumerate([(-0.22, 0.30, 0.14), (0.22, 0.42, 0.12), (0.02, 0.18, 0.17)]):
        p = mid + d * u + nl * v
        o = bpy.data.objects.new("RAIN_瀑布池石_%d" % k, rm)
        coll.objects.link(o)
        zmin = min(q.co.z for q in rm.vertices)
        o.location = (p.x, p.y, GRATE - zmin * s * 0.8 - 0.004)
        o.scale = (s * 1.3, s, s * 0.8)
        o.rotation_euler = (0, 0, k * 1.3)
        kit.tag(o, room=TOWER, level="F2", label_zh="池里大石（坐在格栅上）")
    kit.uv_world_box(bpy.data.objects["RAIN_瀑布池石_0"], "box")
    note("西北塔 v4：天然青苔岩壁两级石台，水帘从 8.22 跌到石台再进池（宽约 0.9 m）；岩缝蕨苔 %d 丛；墙上立体叶丛 %d 丛；浅水卵石池照旧（积水 ≤0.05）" % (n_r, n_f))
    return 0


# ----------------------------------------------------------------------------- v4 地面
def voronoi_cells(seeds, bound):
    cells = []
    for i, s in enumerate(seeds):
        poly = list(bound)
        for j, t in enumerate(seeds):
            if i == j or math.dist(s, t) > 2.2:
                continue
            mx, my = (s[0] + t[0]) / 2, (s[1] + t[1]) / 2
            nx, ny = t[0] - s[0], t[1] - s[1]
            out = []
            for k in range(len(poly)):
                p, q = poly[k - 1], poly[k]
                fp = (p[0] - mx) * nx + (p[1] - my) * ny
                fq = (q[0] - mx) * nx + (q[1] - my) * ny
                if fq <= 0:
                    if fp > 0:
                        u = fp / (fp - fq)
                        out.append((p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u))
                    out.append(q)
                elif fp <= 0:
                    u = fp / (fp - fq)
                    out.append((p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u))
            poly = out
            if len(poly) < 3:
                break
        cells.append(poly)
    return cells


def build_floors(coll):
    use(coll)
    slate = paint("#5F6B5C", 0.82, "防滑石材_苔灰")
    rim = kit.extrude_polygon(room_inner(), FZ - 0.03, FZ, slate, "RAIN_玻璃地板四周石材收边", holes=[HOLE])
    kit.tag(rim, role="floor", room=ROOM, level="F2", label_zh="玻璃地板四周防滑石材收边", collide=True)
    thr = kit.box((2.0, 0.2, 0.03), (-22.25, 21.5, FZ - 0.03), 0, slate, "RAIN_拱门门槛石", anchor="bottom")
    kit.tag(thr, role="floor", room=TOWER, level="F2", label_zh="通塔拱门门槛石")
    poly = RT["polygon"]
    a = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    cp = poly if a > 0 else poly[::-1]
    base = kit.extrude_polygon(cp, FZ - 0.03, FZ - 0.008, paint("#355A1E", 0.95, "石缝青苔"), "RAIN_塔地面_找平层")
    kit.tag(base, role="floor", room=TOWER, level="F2", label_zh="塔地面找平层（石缝里是青苔）")
    rng = random.Random(29)
    seeds = []
    y = 21.6
    row = 0
    while y < 28.6:
        x = -27.6 + (0.3 if row % 2 else 0)
        while x < -20.3:
            seeds.append((x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.18, 0.18)))
            x += 0.62
        y += 0.56
        row += 1
    bound = [(-28.0, 21.0), (-20.0, 21.0), (-20.0, 29.0), (-28.0, 29.0)]
    mats = [paint(h, 0.8, "石板_%d" % k) for k, h in enumerate(("#8E9183", "#A39C8B", "#7C857A", "#9B9D92"))]
    mb = MB()
    k = 0
    for cell, s in zip(voronoi_cells(seeds, bound), seeds):
        if len(cell) < 3:
            continue
        area = sum(cell[i][0] * cell[(i + 1) % len(cell)][1] - cell[(i + 1) % len(cell)][0] * cell[i][1] for i in range(len(cell)))
        if area < 0:
            cell = cell[::-1]
        cx = sum(p[0] for p in cell) / len(cell)
        cy = sum(p[1] for p in cell) / len(cell)
        sh = []
        for p in cell:
            dx, dy = p[0] - cx, p[1] - cy
            L = math.hypot(dx, dy) or 1.0
            sh.append((p[0] - dx / L * 0.026, p[1] - dy / L * 0.026))
        cl = clip_convex(sh, cp)
        if len(cl) < 3:
            continue
        n = len(cl)
        b0 = len(mb.v)
        mi = rng.randrange(4)
        for p in cl:
            mb.v.append((p[0], p[1], FZ - 0.008))
        for p in cl:
            mb.v.append((p[0], p[1], FZ))
        mb.f.append(tuple(b0 + n + i for i in range(n)))
        mb.m.append(mi)
        for i in range(n):
            j = (i + 1) % n
            mb.f.append((b0 + i, b0 + j, b0 + n + j, b0 + n + i))
            mb.m.append(mi)
        k += 1
    tiles = mb.obj("RAIN_塔地面_防滑石材", mats)
    kit.tag(tiles, role="floor", room=TOWER, level="F2", label_zh="西北塔青苔石板小路（防滑火烧面）", collide=True)
    note("地面：玻璃四周石材收边；塔内不规则石板 %d 块、缝里青苔（面层齐平 4.95）" % k)


# ----------------------------------------------------------------------------- v4 吊顶、灯
def build_ceiling_lights(coll, hi):
    use(coll)
    sky = paint("#F1ECE0", 0.95, "吊顶_雨林天青")
    c1 = kit.polygon_floor(room_inner(), CEIL + 0.02, 0.02, sky, "RAIN_吊顶")
    kit.tag(c1, role="ceiling", room=ROOM, level="F2", label_zh="吊顶（防潮石膏板，雨林天青色，带喷雾管）")
    tp = RT["polygon"]
    c2 = kit.polygon_floor(tp, CEIL + 0.02, 0.02, sky, "RAIN_塔吊顶")
    kit.tag(c2, role="ceiling", room=TOWER, level="F2", label_zh="塔吊顶")
    lamp = mat.get("灯罩_暖白")
    mb = MB()
    spots = [(-14.5, 15.5), (-18.0, 15.5), (-21.5, 15.5), (-14.5, 19.0), (-18.0, 19.0), (-21.5, 19.0), (-14.5, 22.6), (-18.0, 22.6)]
    for (x, y) in spots:
        mb.cyl(x, y, CEIL - 0.004, CEIL, 0.06, 16, 0)
    for (x0, y0, x1, y1) in ((-12.55, 13.4, -12.5, 24.4), (-23.25, 13.4, -23.2, 21.1), (-20.0, 24.25, -12.6, 24.3)):
        mb.box(x0, y0, CEIL - 0.006, x1, y1, CEIL, 0)
    mb.cyl(-24.0, 25.0, CEIL - 0.004, CEIL, 0.08, 16, 0)
    lo = mb.obj("RAIN_吊顶灯具", [lamp])
    kit.tag(lo, role="light", room=ROOM, level="F2", label_zh="筒灯和植物墙生长灯条", web_role="lamp")
    L = []
    L.append(kit.light("point", (-15.5, 17.2, 8.2), 75, 3100, 0.08, name="RAIN_房间灯_东", room=ROOM, web_role="night_light"))
    L.append(kit.light("point", (-20.5, 17.2, 8.2), 75, 3100, 0.08, name="RAIN_房间灯_西", room=ROOM, web_role="night_light"))
    L.append(kit.light("point", (-16.5, 21.6, 7.9), 60, 3100, 0.08, name="RAIN_房间灯_北", room=ROOM, web_role="night_light"))
    for k, (p, t) in enumerate([((-23.45, 14.0, 4.87), (-21.0, 16.5, 4.4)), ((-12.55, 24.4, 4.87), (-15.0, 21.5, 4.4)),
                               ((-12.6, 13.6, 4.87), (-15.0, 16.0, 4.4)), ((-20.1, 24.4, 4.87), (-19.6, 21.0, 4.4))]):
        L.append(kit.light("spot", p, 30, 4200, 0.03, name="RAIN_景箱射灯_%d" % k, spot_deg=90, blend=0.8, target=t, room=ROOM))
    L.append(kit.light("point", (POOL_C[0], POOL_C[1], 4.55), 10, 5200, 0.05, name="RAIN_小潭水下灯", room=ROOM))
    L.append(kit.light("point", (-22.6, 20.4, 4.72), 8, 4600, 0.05, name="RAIN_泉眼灯", room=ROOM))
    L.append(kit.light("point", (-18.0, 18.6, 4.86), 14, 4800, 0.05, name="RAIN_景箱中部柔光", room=ROOM))
    # 景箱灯带（藏在钢梁翼缘下，照花；相机和倒影都看不到）
    k = 0
    for (x, y) in ((-21.8, 15.4), (-18.0, 15.4), (-14.2, 15.4), (-21.8, 19.0), (-18.0, 19.0), (-14.2, 19.0),
                   (-18.0, 22.8), (-14.2, 22.8)):
        o = kit.light("area", (x, y, 4.905), 44, 3600, 3.0, name="RAIN_景箱灯带_%d" % k, room=ROOM)
        o.visible_camera = False
        o.visible_glossy = False
        o.visible_transmission = False
        k += 1
    L.append(kit.light("spot", (-23.3, 27.2, 5.60), 90, 5200, 0.03, name="RAIN_瀑布投光", spot_deg=45, blend=0.6,
                       target=(-23.3, 28.2, 7.4), room=TOWER))
    L.append(kit.light("point", (-24.0, 25.0, 8.30), 80, 3600, 0.08, name="RAIN_塔顶灯", room=TOWER, web_role="night_light"))
    if hi is not None:
        use(hi)
        for k, (x, y) in enumerate(spots):
            kit.light("spot", (x, y, CEIL - 0.02), 18, 3400, 0.04, name="RAIN_高精_筒灯_%d" % k, spot_deg=55, blend=0.5,
                      target=(x, y, FZ), room=ROOM)
        use(coll)
    return L


def build_furniture(coll):
    use(coll)
    teak = paint("#8A6440", 0.55, "柚木")
    out = []
    for nm, (x, y), ang, room in (("南长凳", (-16.0, 13.62), 0, ROOM), ("塔长凳", (-25.95, 23.25), 132, TOWER)):
        top = kit.beveled_box((1.6, 0.38, 0.05), (x, y, FZ + 0.40), ang, teak, "RAIN_%s_凳面" % nm, anchor="bottom")
        kit.tag(top, room=room, level="F2", label_zh="柚木长凳", collide=True, float_ok=False)
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for u in (-0.68, 0.68):
            lx, ly = x + c * u, y + s * u
            leg = kit.beveled_box((0.06, 0.34, 0.40), (lx, ly, FZ), ang, teak, "RAIN_%s_凳腿" % nm, anchor="bottom")
            kit.tag(leg, room=room, level="F2")
        out.append(top)
    grip = paint("#2E2F2C", 0.95, "防滑硅胶底")
    fm = flora_mats()
    pads = (((-19.0, 17.9), "#3E8E3A", "#8CCB55", 0.3), ((-15.4, 20.4), "#D9588E", "#F7B6D2", 2.0),
            ((-19.6, 20.9), "#2F7F45", "#9AD06A", 4.1))
    for k, ((x, y), c_edge, c_vein, rot) in enumerate(pads):
        g0 = kit.cylinder(0.40, 0.004, (x, y, FZ), None, grip, "RAIN_趴看地垫_防滑底_%d" % k, segments=28)
        kit.tag(g0, room=ROOM, level="F2", label_zh="地垫防滑硅胶底", collide=True)
        # 睡莲叶 / 花瓣形趴垫：有缺口、叶脉
        g = F.Geo()
        ce, cv = F.lin(c_edge), F.lin(c_vein)
        n = 36
        gap = 0.20
        rows = []
        for ri, (r, z, c) in enumerate(((0.16, 0.090, cv), (0.34, 0.094, ce), (0.43, 0.070, ce), (0.41, 0.004, F.mix(ce, F.lin("#000000"), 0.35)))):
            row = []
            for i in range(n + 1):
                a = rot + gap + (2 * math.pi - 2 * gap) * i / n
                col = c if (i % 4) else F.mix(c, cv, 0.75)
                rr = r * (1 + (0.03 if ri == 2 else 0.0) * math.sin(i * 1.7))
                row.append(g.vert((rr * math.cos(a), rr * math.sin(a), z), col))
            rows.append(row)
        ctr = g.vert((0, 0, 0.088), cv)
        for i in range(n):
            g.face((ctr, rows[0][i], rows[0][i + 1]))
            for ri in range(3):
                g.face((rows[ri][i], rows[ri + 1][i], rows[ri + 1][i + 1], rows[ri][i + 1]))
        for i in (0, n):
            tri = [ctr] + [rows[ri][i] for ri in range(4)]
            g.face(tri if i == n else tri[::-1])
        o = mesh_obj("RAIN_趴看地垫_%d" % k, g, [fm[0]], coll, "趴着往下看的睡莲叶软垫（底面防滑硅胶）", room=ROOM, level="F2", collide=True)
        o.location = (x, y, FZ + 0.004)
        out.append(o)
    note("家具：柚木长凳 2、趴看睡莲叶软垫 3")
    return out


def build_mist(coll, hi):
    use(coll)
    m = bpy.data.materials.get("RAIN_雾片") or mat.paint("#F4F7F6", 1.0, name="RAIN_雾片")
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Alpha"].default_value = 0.035
    try:
        m.surface_render_method = "BLENDED"
    except Exception:   # noqa: BLE001
        pass
    rng = random.Random(77)
    centers = [(-22.3, 20.4), (-21.3, 19.7), (-18.9, 20.1), (-16.6, 19.9), (-15.7, 18.2), (-14.0, 15.8), (-13.3, 14.4)]
    k = 0
    for (x, y) in centers:
        for r, dz in ((0.62, 0.0), (0.45, 0.04), (0.28, 0.08)):
            zz = WATER_Z + 0.07 + dz + rng.uniform(0, 0.02)
            poly = [(x + r * 1.3 * math.cos(2 * math.pi * i / 16) + rng.uniform(-0.05, 0.05),
                     y + r * math.sin(2 * math.pi * i / 16) + rng.uniform(-0.05, 0.05)) for i in range(16)]
            poly = [(min(max(p[0], -23.5), -12.5), min(max(p[1], 13.5), 24.5 if p[0] > -20.0 else 21.0)) for p in poly]
            o = kit.polygon_floor(poly, zz, 0.001, m, "RAIN_雾片_%02d" % k)
            kit.tag(o, room=ROOM, level="F2", label_zh="景箱薄雾（超声波雾化）", x_skipray=True, float_ok=True,
                    x_note="雾片飘在溪面上方")
            k += 1
    bpy.context.view_layer.update()
    mists = [o for o in coll.all_objects if o.name.startswith("RAIN_雾片_")]
    groups = [[], [], []]
    for o in mists:
        x = sum((o.matrix_world @ v.co).x for v in o.data.vertices) / len(o.data.vertices)
        groups[0 if x < -18.0 else (1 if x < -14.6 else 2)].append(o)
    merged = []
    for gi, gr in enumerate(groups):
        bm_ = bmesh.new()
        for o in gr:
            t = o.data.copy()
            t.transform(o.matrix_world)
            bm_.from_mesh(t)
            bpy.data.meshes.remove(t)
        me = bpy.data.meshes.new("RAIN_雾片_合_%d" % gi)
        bm_.to_mesh(me)
        bm_.free()
        me.materials.append(m)
        merged.append(me)
    for o in mists:
        bpy.data.objects.remove(o, do_unlink=True)
    for gi, me in enumerate(merged):
        o = bpy.data.objects.new("RAIN_雾片_%02d" % gi, me)
        coll.objects.link(o)
        kit.tag(o, room=ROOM, level="F2", label_zh="景箱薄雾（超声波雾化）", x_skipray=True, float_ok=True, x_alpha="blend",
                x_note="雾片飘在溪面上方")
    note("雾：3 片很淡的雾片（原 21 片按东西三段并成 3 个节点），只飘在小溪上")



# ----------------------------------------------------------------------------- v4 网页版
FLORA_PREFIX = ("RAIN_梁叶_", "RAIN_花_", "RAIN_壁叶_", "RAIN_墙叶_", "RAIN_冠_", "RAIN_吊花_", "RAIN_岩叶_", "RAIN_凤梨_")
VC_HI = ("RAIN_花叶",)


def kind_of(me):
    n = me.name
    if not n.startswith("RAIN_花原型_"):
        return None
    return n[len("RAIN_花原型_"):].rsplit("_", 1)[0]


def swap_web_mats(me):
    web = flora_mats(True)
    hi = flora_mats(False)
    for i, m in enumerate(me.materials):
        if m is None:
            continue
        for k in range(3):
            if m.name == hi[k].name:
                me.materials[i] = web[k]
        if m.name == "RAIN_低反射玻璃":
            me.materials[i] = glass_web()


def swap_more(me):
    for i, m in enumerate(me.materials):
        if m is None:
            continue
        if m.name == "RAIN_溪水":
            me.materials[i] = stream_web()
        elif m.name == "RAIN_梁边花叶":
            me.materials[i] = beam_mat_web()


def shrink_images():
    """网页档：大石头贴图降到 1K，小动物的降到 512。"""
    for im in bpy.data.images:
        lim = 1024 if im.name.startswith(("mossy_rock", "concrete_moss")) else (512 if im.name.startswith("Image_") else 0)
        if lim and max(im.size) > lim:
            im.scale(lim, lim)


def fix_anim(path, plain):
    """导出器合并实例后没跟着改动画里的节点号：按节点名对回去（名字从不合并实例的同一次导出里取）。"""
    import json, struct

    def load(p):
        b = open(p, "rb").read()
        L = struct.unpack("<I", b[12:16])[0]
        return json.loads(b[20:20 + L]), b[20 + L:]
    j, rest = load(path)
    q, _ = load(plain)
    if not j.get("animations"):
        return 0
    names = {}
    for i, n in enumerate(j["nodes"]):
        names.setdefault(n.get("name"), []).append(i)
    qa = {a.get("name"): a for a in q["animations"]}
    cnt = 0
    for a in j["animations"]:
        b = qa[a.get("name")]
        assert len(a["channels"]) == len(b["channels"]), a.get("name")
        for c, d_ in zip(a["channels"], b["channels"]):
            assert c["target"]["path"] == d_["target"]["path"]
            nm = q["nodes"][d_["target"]["node"]].get("name")
            assert len(names.get(nm, [])) == 1, nm
            c["target"]["node"] = names[nm][0]
            cnt += 1
    for si, sk in enumerate(j.get("skins", [])):
        sk["joints"] = [names[q["nodes"][t].get("name")][0] for t in q["skins"][si]["joints"]]
    js = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + len(rest)) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest
    open(path + ".new", "wb").write(out)
    os.replace(path + ".new", path)
    os.chmod(path, 0o644)
    return cnt


def to_web(coll, ratio=1.0, mobile=False):
    """网页版：花丛换成不带自发光的顶点色材质（同种共用一份网格 → GPU 实例）；手机版换更省的花丛、少摆一部分。"""
    cache = {}
    if mobile:
        for im in bpy.data.images:          # 手机档贴图减半
            if im.name.startswith("花卡图集"):
                continue
            w_, h_ = im.size
            if max(w_, h_) > 512:
                im.scale(w_ // 2, h_ // 2)
        strip_nr()
        drop = ["RAIN_溪岸青苔"]                    # 12 只小动物手机版也都要在（游戏里每只一件）
        for o in list(coll.all_objects):
            n = o.name
            if n.startswith("RAIN_雾片_") and int(n[-2:]) % 3 != 1:
                drop.append(n)
        for nm in drop:
            root = bpy.data.objects.get(nm)
            if root is not None:
                for o in [root] + list(root.children_recursive):
                    bpy.data.objects.remove(o, do_unlink=True)
        for nm in ("RAIN_花毯小花", "RAIN_钢梁叶穗"):
            o = bpy.data.objects.get(nm)
            if o is not None:
                bpy.data.objects.remove(o, do_unlink=True)
        use(coll)
        carpet_and_fringe(coll, True)
    shrink_images()
    # 花、叶：全部换成透明贴片（桌面两层、手机一层）
    cnt = {}
    for o in sorted([o for o in coll.all_objects if o.type == "MESH"], key=lambda o: o.name):
        kind = "brom_red" if o.name == "RAIN_凤梨_01" else kind_of(o.data)
        if not o.name.startswith(FLORA_PREFIX) or kind is None:
            continue
        pre = next(p for p in FLORA_PREFIX if o.name.startswith(p))
        cnt[pre] = cnt.get(pre, 0) + 1
        if mobile and ((pre == "RAIN_梁叶_" and cnt[pre] % 2 == 0) or (pre == "RAIN_花_" and cnt[pre] % 5 in (1, 3)) or (pre == "RAIN_冠_" and cnt[pre] % 4 == 0)):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        top = o.location.z + max(v.co.z for v in o.data.vertices) * o.scale.z
        me, zmax = card_proto(kind, mobile)
        if o.name == "RAIN_凤梨_01":
            me = me.copy()
            me.name = "RAIN_凤梨_01_" + ("手机" if mobile else "网页")
        o.data = me
        if mobile and pre == "RAIN_花_":
            o.scale = tuple(v * 1.2 for v in o.scale)
        if pre == "RAIN_花_":
            o.location.z = min(top, 4.884) - zmax * o.scale.z
    # 蝴蝶（带父子层级的素材，下面的通用减面碰不到）
    done = {}
    for o in list(coll.all_objects):
        if o.type != "MESH" or o.parent is None:
            continue
        r = o
        while r.parent is not None:
            r = r.parent
        if not (r.name.startswith("RAIN_动物_") and ("蝶" in r.name)):
            continue
        nt = sum(len(p.vertices) - 2 for p in o.data.polygons)
        if nt < 120:
            continue
        tgt = int(nt * (0.22 if mobile else 0.35))
        key = (o.data.name, tgt)
        if key not in done:
            done[key] = make_proxy(o.data, tgt, "_手机" if mobile else "_网页")
        o.data = done[key]
    # 其余网格
    seen = {}
    for o in list(coll.all_objects):
        if o.type != "MESH" or kit.is_preview(o):
            continue
        if o.parent is not None:
            if o.name.startswith(("RAIN_鹦鹉", "RAIN_空中蝴蝶")):     # 翅膀和单只蝴蝶：只换材质，不减面
                swap_web_mats(o.data)
            continue
        if o.data.name.startswith("RAIN_花原型_") or o.name == "RAIN_凤梨_01":
            continue
        swap_web_mats(o.data)
        swap_more(o.data)
        if o.name == "RAIN_玻璃地板" and not o.get("x_top_only_done"):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.9], context="FACES")
            bm.to_mesh(o.data)
            bm.free()
            continue
        if o.name.startswith("RAIN_检修板_"):
            if mobile:
                for md in list(o.modifiers):
                    if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                        o.modifiers.remove(md)
            continue
        if o.name == "RAIN_瀑布水池_卵石":
            if PEB.get("list"):
                o.data = pebble_mesh("RAIN_瀑布水池_卵石_" + ("手机" if mobile else "网页"), 1 if mobile else 2, 0.16,
                                     [paint(h, 0.4, "卵石_" + nm) for nm, h in PEB_WEB])
                for i_, m_ in enumerate(o.data.materials):
                    c_ = m_.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value
                    new_ = pbr_mat("卵石", tuple(c_))
                    box_uv(o.data, [p for p in o.data.polygons if p.material_index == i_], UVS["卵石"], o.matrix_world)
                    o.data.materials[i_] = new_
                if mobile:
                    strip_nr()
            continue
        aid = o.get("asset") or ("动物" if o.name.startswith("RAIN_动物_") else None)
        me = o.data
        if me.name in seen:
            continue
        nt = sum(len(p.vertices) - 2 for p in me.polygons)
        tgt = nt
        if o.name == "RAIN_瀑布_青苔石壁":
            tgt = 500 if mobile else 1400
        elif mobile:
            for md in list(o.modifiers):
                if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                    o.modifiers.remove(md)
            if o.name in ("RAIN_空中蝴蝶", "RAIN_瀑布水帘", "RAIN_溪边卵石", "RAIN_景箱地形") or o.name.startswith("RAIN_趴看地垫"):
                tgt = int(nt * {"RAIN_溪边卵石": 0.3, "RAIN_景箱地形": 0.25}.get(o.name, 1.0))
            elif o.name.startswith("RAIN_溪"):
                tgt = int(nt * 0.3)
            elif False:
                tgt = nt
            else:
                tgt = int(nt * (0.29 if nt > 1000 else 0.5)) if nt > 300 else nt
                if aid in PLANT_TRI:
                    tgt = max(tgt, int(0.10 * PLANT_TRI[aid]) + 1)
                if o.name == "RAIN_景箱地形":
                    tgt = int(nt * 0.22)
                if o.name.startswith("RAIN_鹦鹉") or o.name in ("RAIN_大树_树干和板根", "RAIN_藤蔓"):
                    tgt = int(nt * 0.45)
        else:
            tgt = WEB_TARGET.get(aid, nt)
            if o.name == "RAIN_景箱地形":
                tgt = int(nt * 0.55)
        if tgt >= nt:
            continue
        key = (me.name, tgt)
        if key not in cache:
            cache[key] = make_proxy(me, tgt, "_手机" if mobile else "_网页")
            seen[cache[key].name] = cache[key]
        o.data = cache[key]
    if mobile:                                  # 补回手机版的小鸟和橙蝴蝶：减到很省
        for nm, t_body, t_wing in (("RAIN_动物_10_小鸟", 360, 50), ("RAIN_动物_12_橙色帝王蝶", 220, 30)):
            root = bpy.data.objects.get(nm)
            if root is None:
                continue
            for o in [root] + list(root.children):
                tgt = t_body if o is root else t_wing
                if sum(len(q.vertices) - 2 for q in o.data.polygons) > tgt * 1.3:
                    o.data = make_proxy(o.data, tgt, "_手机")


# ----------------------------------------------------------------------------- v4 主流程
def build(coll, args):
    global HI
    HI = None
    posts = build_glass_floor(coll)
    branches = build_box(coll, posts)
    build_floors(coll)
    build_furniture(coll)
    bpy.context.view_layer.update()
    build_box_plants(coll, HI, posts)
    build_animals(coll, branches)
    build_room_walls(coll, HI)
    build_tower(coll, HI)
    build_canopy(coll)
    build_ceiling_lights(coll, HI)
    build_mist(coll, HI)
    use(coll)
    texturize(coll)


VIEWS = [  # 名, 相机, 看向, 焦距
    ("门口_眼高1.1", (-18.0, 13.30, 6.05), (-18.0, 19.2, 4.95), 17.0),
    ("门口_眼高1.6", (-18.0, 13.30, 6.55), (-18.0, 18.8, 4.85), 17.0),
    ("站在玻璃上低头看", (-16.6, 17.0, 6.05), (-16.75, 17.85, 4.75), 20.0),
    ("趴在玻璃上看", (-17.55, 19.35, 5.25), (-17.35, 20.65, 4.70), 24.0),
    ("大树和树冠", (-20.0, 15.6, 6.05), (-13.6, 23.2, 7.05), 18.0),
    ("瀑布塔", (-22.25, 22.0, 6.45), (-23.35, 28.2, 6.55), 22.0),
    ("自选_蹲在墙角", (-12.55, 13.45, 5.55), (-19.0, 20.5, 5.15), 18.0),
    ("自选_从瀑布回看", (-23.75, 27.55, 6.55), (-21.0, 19.0, 5.0), 18.0),
]


def main():
    args = kit.parse_args([("code", CODE), ("views", ""), ("engine", "eevee"), ("res", "960"), ("samples", "24"),
                           ("tag", "v4")])
    kit.reset_scene()
    coll = kit.collection(CODE)
    use(coll)
    build(coll, args)
    no_render = getattr(args, "no_render", False)
    no_export = getattr(args, "no_export", False)
    args.no_render = True
    args.no_export = True
    st = kit.finish(CODE, coll, args, ground_z=TRAY0)
    st["tris_hi_collection"] = 0
    print("三角分解", tri_report(coll, 30))
    st["zone_check_E30"] = dict(rule="改动：总图 zones + 景箱洞多边形内 z 3.55~4.95", outside=my_zone_check(coll))
    out_dir = getattr(args, "out", None) or os.path.join(ROOT, "blender", "out")
    qa_dir = os.path.join(ROOT, "qa", "modules", CODE)
    renders = []
    if not no_render:
        kit.room_preview([ROOM, TOWER, "F2_CORR_W"])
        preview_fix()
        sc = bpy.context.scene
        sc.view_settings.exposure = 0.35
        sel = [v for v in args.views.split(",") if v]
        views = [v for v in VIEWS if not sel or v[0] in sel]
        eng = "CYCLES" if args.engine == "cycles" else "BLENDER_EEVEE"
        w = int(args.res)
        for nm, loc, tgt, lens in views:
            if eng == "CYCLES":
                sc.cycles.use_denoising = True
                sc.cycles.transparent_max_bounces = 24
                sc.cycles.max_bounces = 6
            renders.append(kit.qa_render(os.path.join(qa_dir, "%s_%s.png" % (args.tag, nm)), loc, tgt, lens, eng,
                                         res=(w, w * 9 // 16), world="day", samples=int(args.samples)))
            print("出图", nm, round(time.time() - T0, 1))
        if "夜景" in sel:
            sc.view_settings.exposure = 1.6
            renders.append(kit.qa_render(os.path.join(qa_dir, "%s_夜景.png" % args.tag), (-18.0, 13.30, 6.55), (-18.0, 18.8, 5.2),
                                         17.0, eng, res=(w, w * 9 // 16), world="night", samples=int(args.samples)))
        kit.clear_preview()
    st["renders"] = renders
    if not no_export:
        to_web(coll)
        stw = kit.stats(coll)
        st["web"] = dict(tris_total=stw["tris_total"], tris_unique=stw["tris_unique"], n_images=stw["n_images"],
                         lights=stw["lights"], materials=stw["n_materials"])
        st["web"]["glb"] = kit.export_glb(os.path.join(out_dir, CODE + ".glb"), coll, root=CODE, anim=False)   # 翅膀由网页扇，不带动画
        st["web"]["tri_breakdown"] = tri_report(coll)
        to_web(coll, mobile=True)
        stm = kit.stats(coll)
        st["mobile"] = dict(tris_total=stm["tris_total"], tris_unique=stm["tris_unique"])
        st["mobile"]["glb"] = kit.export_glb(os.path.join(out_dir, CODE + "-手机.glb"), coll, root=CODE, anim=False)
        st["mobile"]["tri_breakdown"] = tri_report(coll)
    st["renders"] = renders
    st["notes"] = NOTES
    st["time_s"] = round(time.time() - T0, 1)
    try:
        import resource
        st["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 / 1024, 1)
    except Exception:   # noqa: BLE001
        pass
    with open(os.path.join(out_dir, CODE + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    print("RAIN 完成：高精三角 %d；网页 %s；手机 %s；越界 %d；悬空 %d；替身 %d；峰值 %s MB；用时 %.0f s" % (
        st["tris_total"], st.get("web", {}).get("tris_total"), st.get("mobile", {}).get("tris_total"),
        len(st["zone_check_E30"]["outside"]), len(st["floating"]), len(st["placeholders"]), st.get("peak_rss_mb"),
        time.time() - T0))
    if st["zone_check_E30"]["outside"]:
        print("E30 越界：", st["zone_check_E30"]["outside"][:30])
    if st["floating"]:
        print("悬空：", st["floating"][:30])



# ----------------------------------------------------------------------------- 主流程


def preview_fix():
    """外壳预览：雨林房预览楼板换成带景箱洞的（不然看不到景箱），预览吊顶删掉（本块有自己的吊顶）。"""
    pc = bpy.data.collections.get("_外壳预览")
    for o in list(pc.objects) if pc else []:
        if o.name.startswith("预览_吊顶_") or o.name.startswith("预览_楼板_" + ROOM):
            bpy.data.objects.remove(o, do_unlink=True)
    kit.use(pc)
    sl = kit.extrude_polygon(R["polygon"], 4.62, 4.92, "混凝土_光面", "预览_楼板_雨林房_带洞", holes=[HOLE])
    sl["preview"] = True
    kit.use(_CUR["c"])






main()

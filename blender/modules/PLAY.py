# -*- coding: utf-8 -*-
"""
PLAY.py —— 梦想城堡别墅 · 游乐场（第 5 版 v3）
范围：总图 modules[PLAY].zones（x -112~-42，y -100~-8）。
过山车中心线、倾斜角、车厢节点名和原点、站台高度、两道围栏和上一版一样；其余重做：
  毛毛虫车厢和欧式小火车站（PLAY_coaster）、双层旋转木马（PLAY_carousel）、小摩天轮和咖啡杯（PLAY_rides）、
  入口城堡门楼、售票亭、冰淇淋车、爆米花车、彩旗灯串（PLAY_fair）、花草地、广场、花海、绿雕、风车、迷你城堡（PLAY_garden）。
自绘贴图先跑 PLAY_tex.py（带 PIL 的 python）。同一次运行先出桌面版，再重建低面版导出 PLAY-手机.glb。
"""
import json
import math
import os
import sys

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import bpy   # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import kit   # noqa: E402
import mat   # noqa: E402
import plan  # noqa: E402
import PLAY_mb as PMB  # noqa: E402
import PLAY_coaster as PC  # noqa: E402
import PLAY_carousel as PCR  # noqa: E402
import PLAY_rides as PR  # noqa: E402
import PLAY_fair as PF  # noqa: E402
import PLAY_garden as PGD  # noqa: E402
import PLAY_surf as PSF  # noqa: E402

CODE = "PLAY"
NAME_ZH = "游乐场"
OUT = os.path.join(ROOT, "blender", "out")

PLANJ = json.load(open(os.path.join(ROOT, "00-设计", "master_plan.json"), encoding="utf-8"))
CO = PLANJ["outdoor"]["coaster"]
PG = PLANJ["outdoor"]["playground"]

GROUND_TOP = 0.03        # 地面顶面
HALF_GAUGE = 0.36        # 半轨距
R_RAIL = 0.032
SPINE_DROP = 0.30
R_SPINE = 0.09
CAR_SPACING = 1.75
N_CARS = 4
# 儿童器械和新项目的位置（第 5 版重排：大件靠东边入口，小件挪到西边）
AT = {"swing": (-104.0, -13.5), "slide": (-92.0, -13.5), "sand": (-81.0, -12.5), "tramp": (-76.0, -19.5),
      "carousel": (-58.5, -19.5), "ferris": (-63.6, -13.1), "cups": (-69.0, -14.6)}
PATH_RECTS = [(-43.9, -80.0, -42.05, -17.0),     # 东侧入口带（接站台、儿童区门）
              (-97.0, -25.0, -43.9, -23.0),     # 儿童区南边主路
              (-82.0, -23.0, -80.0, -15.0),     # 去沙坑
              (-71.6, -23.0, -69.6, -17.8),     # 去咖啡杯
              (-46.0, -23.0, -43.9, -17.0)]     # 门口小广场
FONT = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"

M = {}


def mats():
    """本块用到的常数材质（贴图只用 3 套：橡胶地垫、树皮覆盖土、沙）。"""
    if M:
        return M
    M["rail"] = mat.paint("#D8262E", 0.3, name="PLAY_轨道红漆", metallic=0.3, coat=0.4)
    M["station_green"] = mat.paint("#1F4A3A", 0.42, name="PLAY_铁花墨绿", metallic=0.55, coat=0.2)
    M["sup"] = mat.paint("#E9AE2A", 0.46, name="PLAY_支柱黄漆", metallic=0.3, coat=0.08)
    M["conc"] = mat.paint("#B9B2A4", 0.85, name="PLAY_混凝土")
    M["chain"] = mat.paint("#2B2B2D", 0.45, name="PLAY_链条钢", metallic=0.9)
    M["brake"] = mat.paint("#3A3D42", 0.4, name="PLAY_刹车磁铁", metallic=0.7)
    M["copper"] = mat.paint("#B8733C", 0.3, name="PLAY_铜刹车片", metallic=1.0)
    M["steel"] = mat.paint("#C9CBCD", 0.25, name="PLAY_不锈钢", metallic=1.0)
    M["dark"] = mat.paint("#26282B", 0.6, name="PLAY_深灰钢")
    M["wheel"] = mat.paint("#E8E2D0", 0.5, name="PLAY_聚氨酯轮")
    M["seat"] = mat.paint("#1D2F5E", 0.55, name="PLAY_座椅软包蓝")
    M["foam"] = mat.paint("#151515", 0.7, name="PLAY_压杠软垫黑")
    M["white"] = mat.paint("#F1EEE6", 0.38, name="PLAY_白玻璃钢", coat=0.3)
    for k, c in (("car_red", "#D7322B"), ("car_yel", "#F3B521"), ("car_blu", "#2367C6"), ("car_grn", "#2FA35A")):
        M[k] = mat.paint(c, 0.3, name="PLAY_车壳" + k[-3:], coat=0.5)
    M["eye_w"] = mat.paint("#FBFBF8", 0.2, name="PLAY_眼白")
    M["eye_b"] = mat.paint("#111111", 0.15, name="PLAY_眼珠")
    M["roof_r"] = mat.paint("#C9352E", 0.45, name="PLAY_顶棚红")
    M["roof_w"] = mat.paint("#F1EDE3", 0.45, name="PLAY_顶棚白")
    M["post"] = mat.paint("#E9E6DF", 0.4, name="PLAY_白钢柱", metallic=0.3)
    M["deck"] = mat.paint("#C9BFAE", 0.85, name="PLAY_台基")
    M["deck_top"] = "石板铺地"
    M["pave"] = "石板铺地"
    M["curb"] = mat.paint("#B7B2A8", 0.85, name="PLAY_路缘石")
    M["lampiron"] = mat.paint("#24332B", 0.5, name="PLAY_灯柱墨绿", metallic=0.5)
    M["cheek"] = mat.paint("#EE8C9C", 0.5, name="PLAY_腮红")
    M["fence"] = mat.paint("#2E5E3C", 0.45, name="PLAY_围栏绿", metallic=0.3)
    M["fence"].use_backface_culling = False
    M["fence2"] = mat.paint("#2A2C30", 0.45, name="PLAY_安全围栏深灰", metallic=0.3)
    M["fence2"].use_backface_culling = False
    M["gate"] = mat.paint("#F2B01E", 0.35, name="PLAY_闸门黄")
    M["blue"] = mat.paint("#2462B0", 0.35, name="PLAY_蓝漆", metallic=0.3)
    M["green"] = mat.paint("#3E9B4F", 0.35, name="PLAY_绿塑料")
    M["red"] = mat.paint("#D2382F", 0.35, name="PLAY_红塑料")
    M["yellow"] = mat.paint("#F5C02A", 0.3, name="PLAY_黄塑料")
    M["beige"] = mat.paint("#E7D7B4", 0.6, name="PLAY_城堡米色板")
    M["wood"] = mat.paint("#9B6B43", 0.65, name="PLAY_木色")
    M["rubber"] = mat.paint("#1B1B1B", 0.8, name="PLAY_橡胶黑")
    M["gold"] = "金属_金色_亮"
    M["horse_w"] = mat.paint("#F3EFE6", 0.3, name="PLAY_木马白", coat=0.7)
    M["horse_b"] = mat.paint("#8A5531", 0.3, name="PLAY_木马棕", coat=0.7)
    M["mane"] = mat.paint("#D8B35A", 0.5, name="PLAY_鬃毛金")
    M["lamp"] = mat.lamp(8, 3000)
    M["mat_black"] = mat.paint("#121314", 0.9, name="PLAY_蹦床网")
    M["bark"] = mat.paint("#5A3E28", 0.95, name="PLAY_树皮土")
    M["sand"] = "沙"
    return M


# =========================================================================== 小工具
def join(objs, name):
    """把多个物体合成一个网格物体，原点放到世界原点（之后再设 matrix_world）。"""
    objs = [o for o in objs if o is not None]
    for o in objs:
        kit.apply_modifiers(o)
    a = objs[0]
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=a, object=a, selected_objects=objs,
                                       selected_editable_objects=objs):
            bpy.ops.object.join()
    bpy.context.view_layer.update()
    a.data.transform(a.matrix_world)
    a.matrix_world = Matrix.Identity(4)
    a.name = name
    a.data.name = name
    return a


def snap():
    return set(kit._coll(None).all_objects)


def grab(before, name, **tags):
    """把 before 之后新建的网格物体合成一个。"""
    new = [o for o in kit._coll(None).all_objects if o not in before and o.type == "MESH"]
    if not new:
        return None
    o = join(new, name)
    if tags:
        kit.tag(o, **tags)
    return o


def frame_mat(p, t, n):
    """局部 X=右(t×n)、Y=t、Z=n 的变换矩阵。"""
    t = Vector(t).normalized()
    n = Vector(n)
    n = (n - t * n.dot(t)).normalized()
    x = t.cross(n).normalized()
    m = Matrix.Identity(4)
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = x[r], t[r], n[r], p[r]
    return m


def place_m(src, m, name=None):
    o = kit.dup(src, name=name or src.name)
    o.matrix_world = m
    return o


def ellipsoid(c, r, mat_, name, segs=12, rings=8, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(o)
    o.location = Vector(c)
    if rot:
        o.rotation_euler = [math.radians(a) for a in rot]
    me.shade_smooth()
    o.data.materials.append(kit._mat(mat_))
    kit.uv_world_box(o)
    return o


def rod(a, b, r, mat_, name, segs=8):
    """两点间圆杆。"""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = kit.cylinder(r, d.length, (0, 0, 0), None, mat_, name, segments=segs)
    q = d.normalized().to_track_quat("Z", "Y")
    o.matrix_world = Matrix.Translation(a) @ q.to_matrix().to_4x4()
    return o


def bar(a, b, w, h, mat_, name):
    """两点间方杆（截面 w×h，h 方向尽量朝上）。"""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = kit.box((w, d.length, h), (0, 0, 0), None, mat_, name)
    t = d.normalized()
    up = Vector((0, 0, 1)) if abs(t.z) < 0.95 else Vector((1, 0, 0))
    o.matrix_world = frame_mat((a + b) / 2, t, up)
    return o


def as_door(o, hinge, deg, label):
    """能开的门（第 6 版约定第二节）：自己一份网格，原点放在合页门底，关着建；deg 正数＝俯视逆时针。"""
    bpy.context.view_layer.update()
    o.data = o.data.copy()
    o.data.transform(Matrix.Translation(-Vector(hinge)) @ o.matrix_world)
    o.matrix_world = Matrix.Translation(Vector(hinge))
    kit.tag(o, anim="door", role="door", x_open_deg=deg, label_zh=label, clickable=True, float_ok=True)


# =========================================================================== 过山车几何
def track_frames():
    pts = [Vector(p) for p in CO["track"]]
    n = len(pts)
    bank = CO["bank_deg"]
    T = [(pts[(i + 1) % n] - pts[i - 1]).normalized() for i in range(n)]
    turn = []
    for i in range(n):
        a = pts[i] - pts[i - 1]
        b = pts[(i + 1) % n] - pts[i]
        turn.append(a.x * b.y - a.y * b.x)
    Z = Vector((0, 0, 1))
    N, R, signed = [], [], []
    for i in range(n):
        w = sum(turn[(i + k) % n] for k in range(-5, 6))
        s = 1.0 if w > 0 else -1.0          # +1 左转（圆心在左）
        b = math.radians(bank[i]) * s
        n0 = (Z - T[i] * T[i].dot(Z)).normalized()
        r0 = T[i].cross(n0).normalized()
        nn = (n0 * math.cos(b) - r0 * math.sin(b)).normalized()
        N.append(nn)
        R.append(T[i].cross(nn).normalized())
        signed.append(round(bank[i] * s, 2))
    return pts, T, N, R, signed


def arclen(pts):
    s = [0.0]
    for i in range(1, len(pts)):
        s.append(s[-1] + (pts[i] - pts[i - 1]).length)
    return s, s[-1] + (pts[0] - pts[-1]).length


def frame_at(pts, T, N, S, L, s):
    """沿轨弧长 s 处的位置和标架（线性插值）。"""
    s = s % L
    n = len(pts)
    for i in range(n):
        s0 = S[i]
        s1 = S[i + 1] if i + 1 < n else L
        if s0 <= s <= s1:
            t = (s - s0) / max(1e-9, s1 - s0)
            j = (i + 1) % n
            p = pts[i].lerp(pts[j], t)
            tt = (pts[j] - pts[i]).normalized()
            nn = N[i].lerp(N[j], t).normalized()
            return p, tt, nn
    return pts[0], T[0], N[0]


def circle(r, k):
    return [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k)) for i in range(k)]


def bolt(x, z, mtl):
    """枕上的螺栓头：四棱小尖（4 三角）。"""
    me = bpy.data.meshes.new("螺栓")
    k = 0.026
    me.from_pydata([(x - k, 0, z), (x, -k, z), (x + k, 0, z), (x, k, z), (x, 0, z + 0.024)], [],
                   [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
    o = bpy.data.objects.new("螺栓", me)
    kit._coll(None).objects.link(o)
    o.data.materials.append(kit._mat(mtl))
    kit.uv_world_box(o)
    return o


def rail_path(pts, R, N, limit=4.3):
    """画轨道用的点：直的地方并掉（偏差 <0.8 mm），弯的地方插点（Catmull-Rom，过原有的点）。
    返回 [(点, 右向, 上向)]。游戏读的 x_track 仍是原来的 CO["track"]。"""
    n = len(pts)
    th = [math.degrees((pts[i] - pts[i - 1]).angle(pts[(i + 1) % n] - pts[i], 0.0)) for i in range(n)]
    keep, last = [0], 0
    for i in range(1, n):
        j = (i + 1) % n
        a, b = pts[last], pts[j]
        ab = b - a
        ok = i + 1 < n and i - last < 6
        for q in range(last + 1, i + 1):
            if not ok:
                break
            u = max(0.0, min(1.0, (pts[q] - a).dot(ab) / ab.length_squared))
            ok = ((pts[q] - a - ab * u).length < 0.0008 and th[q] < 0.3
                  and N[q].angle(N[last].lerp(N[j], u), 0.0) < 0.02)
        if not (ok and th[last] < 0.3 and th[j] < 0.3):
            keep.append(i)
            last = i
    out = []
    m_ = len(keep)
    for k_ in range(m_):
        i1, i2 = keep[k_], keep[(k_ + 1) % m_]
        i0, i3 = keep[k_ - 1], keep[(k_ + 2) % m_]
        P1, P2 = pts[i1], pts[i2]
        if (i2 - i1) % n > 1:        # 并掉过点的直段
            out.append((P1, R[i1], N[i1]))
            continue
        P0, P3 = pts[i0], pts[i3]
        if (i1 - i0) % n > 1:
            P0 = P1 - (P2 - P1)
        if (i3 - i2) % n > 1:
            P3 = P2 + (P2 - P1)
        c1, c2, c3 = P2 - P0, 2 * P0 - 5 * P1 + 4 * P2 - P3, 3 * P1 - P0 - 3 * P2 + P3
        dv = lambda t: c1 + c2 * (2 * t) + c3 * (3 * t * t)
        ts = [0.0]

        def split(a, b, deep):
            h = (a + b) / 2
            if deep < 5 and math.degrees(dv(a).angle(dv(h), 0.0) + dv(h).angle(dv(b), 0.0)) > limit:
                split(a, h, deep + 1)
                split(h, b, deep + 1)
            else:
                ts.append(b)

        split(0.0, 1.0, 0)
        for t in ts[:-1]:
            p = 0.5 * (2 * P1 + c1 * t + c2 * (t * t) + c3 * (t * t * t))
            out.append((p, R[i1].lerp(R[i2], t).normalized(), N[i1].lerp(N[i2], t).normalized()))
    return out


def build_coaster(lo):
    m = mats()
    pts, T, N, R, signed = track_frames()
    n = len(pts)
    seg = CO["seg"]
    step = 2 if lo else 1
    idx = list(range(0, n, step))
    rs = 3 if lo else 5
    ss = 4 if lo else 6
    path_ = [(pts[i], R[i], N[i]) for i in idx] if lo else rail_path(pts, R, N)   # 手机档轨道由补件整件换成电脑档的
    # ---- 双钢轨 + 中间粗管（按每点倾斜扫掠，圆截面不受扭转影响）
    left = [tuple(p - r_ * HALF_GAUGE - n_ * R_RAIL) for p, r_, n_ in path_]
    right = [tuple(p + r_ * HALF_GAUGE - n_ * R_RAIL) for p, r_, n_ in path_]
    spine = [tuple(p - n_ * SPINE_DROP) for p, r_, n_ in path_]
    o1 = kit.sweep(left, circle(R_RAIL, rs), closed=True, mat=m["rail"], name="PLAY_左轨")
    o2 = kit.sweep(right, circle(R_RAIL, rs), closed=True, mat=m["rail"], name="PLAY_右轨")
    o3 = kit.sweep(spine, circle(R_SPINE, ss), closed=True, mat=m["rail"], name="PLAY_中管")
    trk = join([o1, o2, o3], "COASTER_TRACK")
    kit.tag(trk, label_zh="过山车轨道（约 352 m）", float_ok=True, collide=True,
            x_track=[[round(c, 3) for c in p] for p in CO["track"]], x_bank_signed_deg=signed,
            x_note="轨道中心线点 = 轨面高度；倾斜角正 = 向左倾（左轨低）；车头沿点序方向")
    # ---- 枕（每 1-3 点一根）：两根斜撑 + 轨下横板，链接复制成实例
    parts = [bar((-HALF_GAUGE, 0, -R_RAIL), (-0.06, 0, -SPINE_DROP + 0.04), 0.05, 0.025, m["rail"], "枕撑"),
             bar((HALF_GAUGE, 0, -R_RAIL), (0.06, 0, -SPINE_DROP + 0.04), 0.05, 0.025, m["rail"], "枕撑"),
             kit.box((2 * HALF_GAUGE + 0.08, 0.05, 0.03), (0, 0, -R_RAIL - 0.03), None, m["rail"], "枕横")]
    if not lo:
        for bx in (-HALF_GAUGE + 0.06, -0.1, 0.1, HALF_GAUGE - 0.06):
            parts.append(bolt(bx, -R_RAIL - 0.016, m["steel"]))
    tie = join(parts, "PLAY_轨枕")
    kit.tag(tie, float_ok=True)
    tstep = 7 if lo else 2
    first = True
    for i in range(0, n, tstep):
        mm = frame_mat(pts[i], T[i], N[i])
        if first:
            tie.matrix_world = mm
            first = False
        else:
            place_m(tie, mm)
    # ---- 支柱：彩色单柱 + 顶托 + 混凝土基础；避开下面的轨道
    col = kit.cylinder(0.11, 1.0, (0, 0, 0), None, m["sup"], "PLAY_支柱", segments=8 if lo else 14)
    cap = kit.box((0.34, 0.34, 0.05), (0, 0, 0), None, m["sup"], "PLAY_支柱顶托", anchor="bottom")
    foot = (kit.box((0.7, 0.7, 0.4), (0, 0, 0), None, m["conc"], "PLAY_支柱基础", anchor="bottom") if lo else
            kit.beveled_box((0.7, 0.7, 0.4), (0, 0, 0), None, m["conc"], "PLAY_支柱基础", anchor="bottom",
                            width=0.03, segments=1))
    kit.apply_modifiers(foot)
    kit.tag(cap, float_ok=True)
    placed = []
    skipped = 0
    i = 2
    used_first = False
    while i < n:
        ok_i = None
        for k in range(0, 3):
            j = (i + k) % n
            sp = pts[j] - N[j] * SPINE_DROP
            top = sp.z - R_SPINE - 0.05
            clash = False
            for q in range(n):
                dq = min(abs(q - j), n - abs(q - j))
                if dq < 6:
                    continue
                if (Vector((pts[q].x, pts[q].y)) - Vector((sp.x, sp.y))).length < 1.25 and pts[q].z < top + 0.3:
                    clash = True
                    break
            if not clash:
                ok_i = j
                break
        if ok_i is None:
            skipped += 1
        else:
            j = ok_i
            sp = pts[j] - N[j] * SPINE_DROP
            top = sp.z - R_SPINE - 0.05
            h = top - 0.1
            if h > 0.15:
                if not used_first:
                    col.location = (sp.x, sp.y, 0.1)
                    col.scale = (1, 1, h)
                    cap.location = (sp.x, sp.y, top)
                    foot.location = (sp.x, sp.y, -0.3)
                    used_first = True
                else:
                    kit.dup(col, (sp.x, sp.y, 0.1), scale=(1, 1, h))
                    kit.dup(cap, (sp.x, sp.y, top))
                    kit.dup(foot, (sp.x, sp.y, -0.3))
                placed.append((round(sp.x, 2), round(sp.y, 2), round(h, 2)))
        i += 4 if not lo else 6
    kit.log("支柱 %d 根，避让跳过 %d 处" % (len(placed), skipped))
    # ---- 交叉处上下净空
    gaps = []
    for a in range(n):
        for b in range(a + 8, n):
            if min(b - a, n - (b - a)) < 8:
                continue
            if (Vector((pts[a].x, pts[a].y)) - Vector((pts[b].x, pts[b].y))).length < 1.0:
                gaps.append((a, b, round(abs(pts[a].z - pts[b].z), 2)))
    # ---- 链条提升（seg=lift）
    lift = [i for i in range(n) if seg[i] == "lift"]
    cpath = [tuple(pts[i] - N[i] * 0.07) for i in lift]
    trough = kit.sweep(cpath, [(-0.07, 0.0), (0.07, 0.0), (0.07, -0.12), (-0.07, -0.12)], closed=False,
                       mat=m["dark"], name="PLAY_链条槽")
    kit.tag(trough, float_ok=True, label_zh="提升链条")
    if not lo:
        link = kit.box((0.05, 0.09, 0.03), (0, 0, 0), None, m["chain"], "PLAY_链节")
        dog = kit.box((0.04, 0.03, 0.07), (0, 0, 0.04), None, m["chain"], "PLAY_链爪")
        bpy.data.objects.remove(dog)
        kit.tag(link, float_ok=True)
        S, L = arclen(pts)
        s0, s1 = S[lift[0]], S[lift[-1]]
        s = s0
        firstl = True
        cnt = 0
        while s < s1:
            p, t, nn = frame_at(pts, T, N, S, L, s)
            mm = frame_mat(p - nn * 0.035, t, nn)
            # 每 6 节一个链爪，其余只放链节
            if firstl:
                link.matrix_world = mm
                firstl = False
            else:
                place_m(link, mm)
            s += 0.25
            cnt += 1
        # 防倒溜齿条（提升段两侧）
        rack = kit.sweep([tuple(pts[i] - N[i] * 0.16 + R[i] * 0.13) for i in lift],
                         [(-0.015, 0), (0.015, 0), (0.015, -0.06), (-0.015, -0.06)], closed=False, mat=m["dark"],
                         name="PLAY_防倒溜齿条")
        kit.tag(rack, float_ok=True)
    # ---- 磁力刹车（seg=brake）：每 1 m 一组磁铁夹板
    br = [i for i in range(n) if seg[i] == "brake"]
    pl = [kit.box((0.03, 0.8, 0.16), (-0.035, 0, -SPINE_DROP + R_SPINE + 0.1), None, m["brake"], "磁铁"),
          kit.box((0.03, 0.8, 0.16), (0.035, 0, -SPINE_DROP + R_SPINE + 0.1), None, m["brake"], "磁铁"),
          kit.box((0.16, 0.8, 0.03), (0, 0, -SPINE_DROP + R_SPINE + 0.015), None, m["gate"], "刹车底座")]
    unit = join(pl, "PLAY_磁力刹车")
    kit.tag(unit, float_ok=True, label_zh="磁力刹车")
    for k, i in enumerate(br):
        mm = frame_mat(pts[i], T[i], N[i])
        if k == 0:
            unit.matrix_world = mm
        else:
            place_m(unit, mm)
    # 站台段的推送轮（两侧小胶轮，示意）
    return dict(pts=pts, T=T, N=N, R=R, signed=signed, supports=placed, skipped=skipped, gaps=gaps)


def place_train(cf, lo):
    pts, T, N = cf["pts"], cf["T"], cf["N"]
    S, L = arclen(pts)
    s_front = 11.5        # 车 1 中心离 0 号点（站台南端）的弧长
    cars = []
    for k in range(1, N_CARS + 1):
        car = PC.build_car(k, lo)
        p, t, nn = frame_at(pts, T, N, S, L, s_front - (k - 1) * CAR_SPACING)
        car.matrix_world = frame_mat(p, -t, nn)   # 本地 +Y 朝车尾 → 车头 -Y 朝行进方向
        cars.append(car)
    return cars, s_front


# =========================================================================== 站台
def leaf(name, hinge_xy, free_xy, z0, z1, mat_, iron, gold):
    """一扇门：方框 + 竖条（缝 ≤0.09）+ 中横档 + 下裙板 + 两只合页 + 两面把手 + 柱头球。合页端 → 自由端。"""
    a, b = Vector((hinge_xy[0], hinge_xy[1], 0)), Vector((free_xy[0], free_xy[1], 0))
    u = (b - a).normalized()
    v = Vector((-u.y, u.x, 0))
    L = (b - a).length
    mb = PMB.MB()
    at = lambda s, z, w=0.0: a + u * s + v * w + Vector((0, 0, z))
    for s in (0.025, L - 0.025):
        mb.tube([at(s, z0), at(s, z1)], 0.027, mat_, 4)
        mb.ball(tuple(at(s, z1 + 0.035)), 0.033, gold, 6, 4)
    for z, r in ((z0 + 0.025, 0.026), (z0 + 0.27, 0.018), (z1 - 0.15, 0.014), (z1 - 0.025, 0.026)):
        mb.tube([at(0.025, z), at(L - 0.025, z)], r, mat_, 4, caps=False)
    k = max(2, int(math.ceil((L - 0.05) / 0.098)))
    for i in range(1, k):
        s = 0.025 + (L - 0.05) * i / k
        mb.tube([at(s, z0 + 0.27), at(s, z1 - 0.025)], 0.011, mat_, 3, caps=False)
    mb.poly([at(0.03, z0 + 0.03), at(L - 0.03, z0 + 0.03), at(L - 0.03, z0 + 0.265), at(0.03, z0 + 0.265)], mat_)
    for z in (z0 + 0.14, z1 - 0.2):      # 合页
        mb.tube([at(0.005, z - 0.05), at(0.005, z + 0.05)], 0.036, iron, 6)
        mb.tube([at(0.02, z), at(min(0.3, L * 0.35), z)], 0.016, iron, 4)
    zh = z0 + (z1 - z0) * 0.62
    for w in (-1, 1):                    # 两面把手
        mb.tube([at(L - 0.14, zh - 0.08, w * 0.015), at(L - 0.12, zh - 0.07, w * 0.062),
                 at(L - 0.12, zh + 0.07, w * 0.062), at(L - 0.14, zh + 0.08, w * 0.015)], 0.014, iron, 4)
    return mb.build(name, float_ok=True)


def build_station(lo):
    m = mats()
    st = CO["station"]
    pz = st["platform_z"]
    x0, x1, y0, y1 = -45.25, -43.0, -74.0, -57.0
    plinth = kit.extrude_polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0.0, pz - 0.04, m["deck"], "PLAY_站台基座")
    top = kit.beveled_box((x1 - x0, y1 - y0, 0.04), ((x0 + x1) / 2, (y0 + y1) / 2, pz - 0.04), None, m["deck_top"],
                          "PLAY_站台面", anchor="bottom", width=0.01, segments=1)
    kit.tag(top, role="floor", collide=True, label_zh="过山车站台")
    kit.tag(plinth, collide=True)
    # 黄色警示边（靠轨一侧）
    kit.box((0.12, y1 - y0, 0.005), (x0 + 0.06, (y0 + y1) / 2, pz), None, m["gate"], "PLAY_站台警示边", anchor="bottom")
    # 楼梯（东侧外，南上北下）：落地 5 级 + 平台
    for side, ys, dirn in (("南", y0, -1), ("北", y1, 1)):
        land_y = ys - dirn * 0.5
        kit.box((1.0, 1.0, pz - 0.04), (-42.5, land_y, 0), None, m["deck"], "PLAY_楼梯平台" + side, anchor="bottom")
        kit.box((1.0, 1.0, 0.04), (-42.5, land_y, pz - 0.04), None, m["deck_top"], "PLAY_楼梯平台面" + side,
                anchor="bottom")
        for kk in range(1, 5):
            h = 0.2 * kk
            yy = ys + dirn * (0.3 * (4 - kk) + 0.15)
            kit.box((1.0, 0.3, h), (-42.5, yy, 0), None, m["deck"], "PLAY_踏步" + side, anchor="bottom")
        # 扶手（外侧）
        ya = ys + dirn * 1.35
        b1 = snap()
        hr = [(-42.025, ya, 0.2 + 0.9), (-42.025, ys + dirn * 0.15, pz + 0.9), (-42.025, ys - dirn * 1.0, pz + 0.9)]
        kit.sweep(hr, circle(0.022, 8), closed=False, mat=m["steel"], name="PLAY_楼梯扶手" + side)
        for p in hr:
            rod((p[0], p[1], p[2] - 0.92 if p is not hr[0] else GROUND_TOP), p, 0.02, m["steel"], "PLAY_扶手立杆" + side, 8)
        grab(b1, "PLAY_楼梯扶手" + side, label_zh="楼梯扶手")
        # 入口/出口闸门（楼梯脚）
        nm_ = "入口" if side == "南" else "出口"
        gy = ys + dirn * 1.6
        hx_, fx_ = (-42.07, -43.0) if side == "南" else (-43.0, -42.07)   # 入口门合页在东柱，西道让开
        g = leaf("PLAY_" + nm_ + "闸门", (hx_, gy), (fx_, gy), 0.15, 1.05, m["gate"], m["dark"], m["yellow"])
        as_door(g, (hx_, gy, GROUND_TOP), 90, nm_ + "闸门")
        b0 = snap()
        for sx in (-42.03, -43.05):
            kit.box((0.06, 0.06, 1.1), (sx, gy, 0.0), None, m["dark"], "PLAY_闸门柱", anchor="bottom")
        grab(b0, "PLAY_闸门柱_" + nm_, label_zh=nm_ + "闸门柱")
    # 操作台
    b3 = snap()
    kit.beveled_box((0.6, 0.5, 1.0), (-43.45, -70.5, pz), None, m["post"], "PLAY_操作台", anchor="bottom", width=0.02)
    kit.box((0.5, 0.4, 0.02), (-43.45, -70.5, pz + 1.0), (0, -15, 0), m["dark"], "PLAY_操作面板", anchor="bottom")
    for sx_ in (-1, 1):              # 前后两面：嵌板、门缝、拉手；背面带散热缝和三个按钮
        xf = -43.45 + sx_ * 0.301
        kit.box((0.006, 0.42, 0.72), (xf, -70.5, pz + 0.12), None, m["steel"], "PLAY_台嵌板", anchor="bottom")
        for dy_, zz_, sy_, sz_ in ((0.0, 0.12, 0.42, 0.012), (0.0, 0.83, 0.42, 0.012), (-0.21, 0.12, 0.012, 0.72),
                                   (0.21, 0.12, 0.012, 0.72), (0.0, 0.12, 0.008, 0.72)):
            kit.box((0.008, sy_, sz_), (xf + sx_ * 0.004, -70.5 + dy_, pz + zz_), None, m["dark"], "PLAY_台缝",
                    anchor="bottom")
        for dy_ in (-0.05, 0.05):
            kit.box((0.025, 0.02, 0.12), (xf + sx_ * 0.012, -70.5 + dy_, pz + 0.45), None, m["dark"], "PLAY_台拉手",
                    anchor="bottom")
    for q_ in range(3):
        kit.box((0.01, 0.28, 0.014), (-43.141, -70.5, pz + 0.18 + 0.04 * q_), None, m["dark"], "PLAY_台散热缝",
                anchor="bottom")
    for dy_, c_ in ((-0.12, "red"), (0.0, "yellow"), (0.12, "green")):
        kit.box((0.025, 0.05, 0.05), (-43.135, -70.5 + dy_, pz + 0.72), None, m[c_], "PLAY_台按钮", anchor="bottom")
        kit.cylinder(0.032, 0.05, (-43.46, -70.5 + dy_, pz + 1.0), None, m[c_], "PLAY_台钮", segments=8)
    grab(b3, "PLAY_操作台", label_zh="操作台")
    car_y = [-61.5 - q * CAR_SPACING for q in range(N_CARS)]
    PC.station(pz, x0, x1, y0, y1, car_y, GROUND_TOP, lo)



# =========================================================================== 围栏
def fence_src(h, mtl, name, lo, length=2.4):
    P = [] if lo else [kit.box((length, 0.04, 0.05), (length / 2, 0, h - 0.025), None, mtl, "上横")]
    if not lo:
        P.append(kit.box((length, 0.04, 0.04), (length / 2, 0, 0.1), None, mtl, "下横"))
    if True:          # 竖条：单片四边形
        bm = bmesh.new()
        nb = int(length / (0.3 if lo else 0.12))
        for i in range(nb):
            x = (i + 0.5) * length / nb
            if lo and i == 0:
                top = [bm.verts.new((0, 0, h - 0.05)), bm.verts.new((length, 0, h - 0.05)),
                       bm.verts.new((length, 0, h)), bm.verts.new((0, 0, h))]
                bm.faces.new(top)
            vs = [bm.verts.new((x - 0.009, 0, 0.12)), bm.verts.new((x + 0.009, 0, 0.12)),
                  bm.verts.new((x + 0.009, 0, h - 0.05)), bm.verts.new((x - 0.009, 0, h - 0.05))]
            bm.faces.new(vs)
        me = bpy.data.meshes.new("竖条")
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new("竖条", me)
        kit._coll(None).objects.link(o)
        o.data.materials.append(kit._mat(mtl))
        kit.uv_world_box(o)
        P.append(o)
    if lo:          # 手机版：一段 = 一片带透贴图
        for o_ in P:
            bpy.data.objects.remove(o_, do_unlink=True)
        mb = PMB.MB()
        PMB.bar_panel(mb, (0, 0, 0), (length, 0, 0), h, 0 if "安全" in kit._mat(mtl).name else 1)
        o = mb.build(name)
    else:
        o = join(P, name)
    kit.tag(o, float_ok=True)
    return o


def run_fence(paths, h, mtl, name, lo):
    """沿若干折线排围栏：每段按 ≤2.4 m 分片（同一网格缩放实例）+ 方柱。"""
    src = fence_src(h, mtl, name + "_片", lo)
    post = kit.box((0.07, 0.07, h + 0.05), (0, 0, 0), None, mtl, name + "_柱", anchor="bottom")
    first = [True, True]
    npanel = 0
    for path in paths:
        P = [Vector((p[0], p[1], GROUND_TOP)) for p in path]
        for a, b in zip(P, P[1:]):
            d = b - a
            L = d.length
            if L < 0.05:
                continue
            k = max(1, int(math.ceil(L / 2.4)))
            yaw = math.atan2(d.y, d.x)
            for q in range(k):
                p = a + d * (q / k)
                mm = Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(L / k / 2.4, 4, (1, 0, 0))
                if first[0]:
                    src.matrix_world = mm
                    first[0] = False
                else:
                    place_m(src, mm)
                npanel += 1
                pp = Vector((p.x, p.y, GROUND_TOP))
                if lo and npanel % 2 == 0 and not first[1]:
                    continue
                if first[1]:
                    post.location = pp
                    first[1] = False
                else:
                    kit.dup(post, pp)
        kit.dup(post, P[-1])
    return npanel


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def offset_hull(h, d, arc_step_deg=20):
    """凸包外扩 d（转角画圆弧），逆时针点列。"""
    out = []
    n = len(h)
    for i in range(n):
        p = Vector(h[i])
        a = Vector(h[i - 1])
        b = Vector(h[(i + 1) % n])
        e0 = (p - a).normalized()
        e1 = (b - p).normalized()
        n0 = Vector((e0.y, -e0.x))      # 逆时针多边形的外法线 = 右手
        n1 = Vector((e1.y, -e1.x))
        a0 = math.atan2(n0.y, n0.x)
        a1 = math.atan2(n1.y, n1.x)
        while a1 < a0:
            a1 += 2 * math.pi
        k = max(1, int((a1 - a0) / math.radians(arc_step_deg)))
        for q in range(k + 1):
            t = a0 + (a1 - a0) * q / k
            out.append((p.x + d * math.cos(t), p.y + d * math.sin(t)))
    # 去掉重复点
    res = []
    for p in out:
        if not res or (Vector(p) - Vector(res[-1])).length > 0.05:
            res.append(p)
    return res


def coaster_fence_paths(poly):
    """把围栏圈在站台处（x>-46，-74<y<-57）剪开，返回一条开口折线。"""
    def inwin(p):
        return p[0] > -46.0 and -74.0 < p[1] < -57.0
    pts = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        pts.append(a)
        # 线段穿过窗口上下边时插入交点
        for yc in (-74.0, -57.0):
            if (a[1] - yc) * (b[1] - yc) < 0:
                t = (yc - a[1]) / (b[1] - a[1])
                x = a[0] + t * (b[0] - a[0])
                if x > -46.0:
                    pts.append((x, yc))
    # 去掉落在窗口里的点，再在中点落在窗口里的线段处断开
    pts = [p for p in pts if not inwin(p)]
    n = len(pts)
    cut = [i for i in range(n) if inwin(((pts[i][0] + pts[(i + 1) % n][0]) / 2, (pts[i][1] + pts[(i + 1) % n][1]) / 2))]
    if not cut:
        return [pts + [pts[0]]]
    paths = []
    for k, c in enumerate(cut):
        nxt = cut[(k + 1) % len(cut)]
        seq = []
        i = (c + 1) % n
        while True:
            seq.append(pts[i])
            if i == nxt:
                break
            i = (i + 1) % n
        if len(seq) > 1:
            paths.append(seq)
    return paths


# =========================================================================== 儿童区
def build_swing(cx, cy, lo):
    m = mats()
    L = 7.2
    H = 2.4
    xa, xb = cx - L / 2, cx + L / 2
    b0 = snap()
    for xx in (xa, xb):
        for sy in (-1, 1):
            rod((xx, cy + sy * 1.05, GROUND_TOP), (xx, cy, H), 0.045, m["blue"], "PLAY_秋千腿", 10 if not lo else 6)
        kit.cylinder(0.09, 0.08, (xx, cy, H - 0.02), None, m["blue"], "PLAY_秋千腿接头", segments=10)
        bar((xx, cy - 0.7, 0.9), (xx, cy + 0.7, 0.9), 0.04, 0.04, m["blue"], "PLAY_秋千腿横撑")
    beam = rod((xa - 0.1, cy, H + 0.03), (xb + 0.1, cy, H + 0.03), 0.06, m["blue"], "PLAY_秋千横梁", 12 if not lo else 6)
    grab(b0, "PLAY_秋千架", label_zh="秋千（4 座）", clickable=True)
    xs = [cx - 2.4, cx - 0.8, cx + 0.8, cx + 2.4]
    for i, x in enumerate(xs):
        sz = 0.45
        for sx in (-0.2, 0.2):
            c = rod((x + sx, cy, sz + 0.05), (x + sx, cy, H), 0.007, m["steel"], "PLAY_秋千链", 6)
            kit.tag(c, role="hanging")
        if i in (0, 3):
            s = kit.beveled_box((0.44, 0.17, 0.03), (x, cy, sz), None, m["rubber"], "PLAY_秋千座_平板",
                                anchor="bottom", width=0.012, segments=2)
        else:
            s = kit.beveled_box((0.42, 0.36, 0.3), (x, cy, sz - 0.1), None, m["red"], "PLAY_秋千座_幼儿兜",
                                anchor="bottom", width=0.08, segments=2 if not lo else 1)
        kit.tag(s, role="hanging", label_zh="秋千座")


def build_slide_tower(cx, cy, lo):
    m = mats()
    w = 2.0
    pz = 1.5
    # 四根角柱
    for sx in (-1, 1):
        for sy in (-1, 1):
            kit.box((0.12, 0.12, 3.0), (cx + sx * (w / 2 - 0.06), cy + sy * (w / 2 - 0.06), GROUND_TOP), None,
                    m["wood"], "PLAY_滑梯塔柱", anchor="bottom")
    deck = kit.box((w, w, 0.06), (cx, cy, pz - 0.06), None, m["wood"], "PLAY_滑梯塔平台", anchor="bottom")
    kit.tag(deck, float_ok=True)
    # 城堡墙板（带垛口）：北、西两面整墙，东面开爬梯口，南面开滑梯口
    def wall(p0, p1, gap=None):
        a, b = Vector(p0), Vector(p1)
        L = (b - a).length
        d = (b - a).normalized()
        yaw = math.degrees(math.atan2(d.y, d.x))
        segs = [(0, L)] if gap is None else [(0, gap[0]), (gap[1], L)]
        for s0, s1 in segs:
            if s1 - s0 < 0.05:
                continue
            c = a + d * ((s0 + s1) / 2)
            o = kit.beveled_box((s1 - s0, 0.05, 0.75), (c.x, c.y, pz), yaw, m["beige"], "PLAY_城堡墙板",
                                anchor="bottom", width=0.015)
            kit.tag(o, float_ok=True)
            nm = int((s1 - s0) / 0.36)
            for q in range(nm):
                if q % 2 == 0:
                    cc = a + d * (s0 + (q + 0.5) * (s1 - s0) / nm)
                    mm = kit.box(((s1 - s0) / nm, 0.06, 0.2), (cc.x, cc.y, pz + 0.75), yaw, m["beige"], "PLAY_垛口",
                                 anchor="bottom")
                    kit.tag(mm, float_ok=True)
    h = w / 2
    wall((cx - h, cy + h), (cx + h, cy + h))
    wall((cx - h, cy - h), (cx - h, cy + h))
    wall((cx + h, cy - h), (cx + h, cy + h), gap=(0.5, 1.5))
    wall((cx - h, cy - h), (cx + h, cy - h), gap=(0.55, 1.45))
    # 尖顶（四柱撑起的红色圆锥 + 小旗）
    b0 = snap()
    roof = kit.lathe([(0, 0), (1.25, 0), (1.2, 0.08), (0, 1.3)], 16 if not lo else 8, (cx, cy, 3.0), None,
                     m["red"], "PLAY_滑梯塔尖顶")
    kit.tag(roof, float_ok=True, label_zh="城堡滑梯塔", clickable=True)
    rod((cx, cy, 4.25), (cx, cy, 4.9), 0.015, m["steel"], "PLAY_旗杆")
    flag = kit.box((0.4, 0.01, 0.25), (cx + 0.2, cy, 4.62), None, m["yellow"], "PLAY_小旗", anchor="bottom")
    grab(b0, "PLAY_滑梯塔尖顶", label_zh="城堡滑梯塔", clickable=True, float_ok=True)
    # 东面爬梯（倾斜踏板梯）
    b1 = snap()
    for q in range(5):
        z = 0.3 * (q + 1)
        x = cx + h + 1.2 - 0.24 * (q + 1)
        t = kit.box((0.24, 1.0, 0.04), (x, cy, z - 0.04), None, m["green"], "PLAY_爬梯踏板", anchor="bottom")
        kit.tag(t, float_ok=True)
    for sy in (-0.53, 0.53):
        rod((cx + h + 1.3, cy + sy, GROUND_TOP), (cx + h, cy + sy, pz), 0.03, m["green"], "PLAY_爬梯侧梁", 8)
        rod((cx + h + 1.3, cy + sy, 0.9), (cx + h, cy + sy, pz + 0.75), 0.022, m["yellow"], "PLAY_爬梯扶手", 8)
    grab(b1, "PLAY_爬梯", label_zh="爬梯")
    # 南面滑梯：U 形槽沿折线下滑，末端水平缓冲
    path = [(cx, cy - h + 0.05, pz), (cx, cy - h - 0.6, pz - 0.15), (cx, cy - h - 2.4, 0.55), (cx, cy - h - 3.2, 0.32),
            (cx, cy - h - 3.7, 0.3)]
    prof = [(-0.3, 0.25), (-0.27, 0.25), (-0.27, 0.03), (0.27, 0.03), (0.27, 0.25), (0.3, 0.25), (0.3, 0.0),
            (-0.3, 0.0)]
    sl = kit.sweep(path, prof, closed=False, mat=m["yellow"], name="PLAY_滑梯")
    kit.tag(sl, label_zh="滑梯", clickable=True, float_ok=True)
    for yy, zz in ((cy - h - 2.4, 0.55), (cy - h - 3.4, 0.3)):
        for sx in (-0.25, 0.25):
            kit.cylinder(0.035, zz - GROUND_TOP, (cx + sx, yy, GROUND_TOP), None, m["green"], "PLAY_滑梯腿",
                         segments=8)
    # 西面攀岩墙（板 + 彩色抓手）
    cw = kit.box((0.06, 1.6, 1.5), (cx - h - 0.55, cy, GROUND_TOP + 0.05), (0, 20, 0), m["blue"], "PLAY_攀岩板",
                 anchor="bottom")
    kit.tag(cw, float_ok=True)
    if not lo:
        cols = [m["red"], m["yellow"], m["green"]]
        for q in range(9):
            yy = cy - 0.6 + (q % 3) * 0.6
            zz = 0.35 + (q // 3) * 0.42
            xx = cx - h - 0.55 - 0.03 + math.tan(math.radians(20)) * (zz - 0.05)
            e = ellipsoid((xx - 0.04, yy, zz), (0.05, 0.07, 0.05), cols[q % 3], "PLAY_攀岩抓手", 8, 6)
            kit.tag(e, role="wall_mounted")


def build_sandpit(cx, cy, lo):
    m = mats()
    s = 4.6
    h = s / 2
    for (a, b, rot) in (((cx, cy + h - 0.15), s, 0), ((cx, cy - h + 0.15), s, 0), ((cx - h + 0.15, cy), s - 0.6, 90),
                        ((cx + h - 0.15, cy), s - 0.6, 90)):
        o = kit.beveled_box((b, 0.3, 0.32), (a[0], a[1], GROUND_TOP), rot, m["wood"], "PLAY_沙坑木边",
                            anchor="bottom", width=0.04, segments=2)
        kit.tag(o, label_zh="沙坑", clickable=True)
    sand = kit.polygon_floor([(cx - h + 0.3, cy - h + 0.3), (cx + h - 0.3, cy - h + 0.3), (cx + h - 0.3, cy + h - 0.3),
                              (cx - h + 0.3, cy + h - 0.3)], 0.22, 0.19, m["sand"], "PLAY_沙面")
    kit.tag(sand, role="floor")
    # 小桶和小铲（玩具）
    b = kit.lathe([(0, 0), (0.08, 0), (0.1, 0.14), (0.095, 0.14), (0, 0.01)], 12, (cx + 0.8, cy - 0.5, 0.22), None,
                  m["red"], "PLAY_玩具桶")
    kit.tag(b, label_zh="玩具小桶")
    kit.box((0.06, 0.25, 0.02), (cx - 0.6, cy + 0.4, 0.22), 30, m["blue"], "PLAY_玩具铲", anchor="bottom")
    # 坐边加宽（角上座板）
    for sx in (-1, 1):
        kit.beveled_box((0.6, 0.6, 0.04), (cx + sx * (h - 0.3), cy - h + 0.3, 0.35), 0, m["wood"], "PLAY_沙坑角座",
                        anchor="bottom", width=0.01)


def build_trampoline(cx, cy, lo):
    m = mats()
    seg = 24 if lo else 48
    ring = kit.lathe([(1.25, GROUND_TOP), (1.25, 0.07), (1.32, 0.1), (1.62, 0.1), (1.7, 0.07), (1.7, GROUND_TOP)], seg,
                     (cx, cy, 0), None, m["blue"], "PLAY_蹦床护垫")
    kit.tag(ring, label_zh="地埋蹦床", clickable=True)
    kit.cylinder(1.26, 0.05, (cx, cy, 0.0), None, m["mat_black"], "PLAY_蹦床网面", segments=seg)


# =========================================================================== 灯、凳、入口
def text_mesh(s, size, depth, mat_, name, align="CENTER"):
    """文字转网格（默认原点在文字中下，躺在 XY 平面、朝 +Z）。"""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = s
    cu.size = size
    cu.extrude = depth
    cu.align_x = align
    cu.align_y = "BOTTOM"
    try:
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    except Exception as e:  # 没字体就用默认（只有西文）
        kit.warn("中文字体没载入：%s" % e)
    cu.resolution_u = 1
    ob = bpy.data.objects.new(name, cu)
    kit._coll(None).objects.link(ob)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(ob)
    o = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(o)
    o.data.materials.clear()
    o.data.materials.append(kit._mat(mat_))
    kit.uv_world_box(o)
    return o


def stand_up(o, loc, yaw_deg):
    """把躺着的文字竖起来：文字 +Y → 世界 +Z，正面朝 yaw 方向的 -Y 侧旋转后。"""
    o.matrix_world = (Matrix.Translation(loc) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
                      @ Matrix.Rotation(math.radians(90), 4, "X"))
    return o


def lamp_src(m):
    P = [kit.cylinder(0.13, 0.12, (0, 0, 0), None, m["lampiron"], "灯座", segments=10),
         kit.cylinder(0.045, 3.0, (0, 0, 0.12), None, m["lampiron"], "灯杆", segments=8, r_top=0.035),
         kit.lathe([(0, 0), (0.12, 0), (0.15, 0.06), (0.13, 0.08)], 8, (0, 0, 3.1), None, m["lampiron"], "灯托"),
         kit.lathe([(0.09, 0), (0.14, 0.32), (0.0, 0.33)], 8, (0, 0, 3.18), None, m["lamp"], "灯罩"),
         kit.lathe([(0.17, 0), (0.2, 0.02), (0.06, 0.14), (0, 0.16)], 8, (0, 0, 3.5), None, m["lampiron"], "灯帽")]
    o = join(P, "PLAY_庭院灯柱")
    kit.tag(o, label_zh="庭院灯", web_role="lamp")
    return o


def build_lamps(lo):
    m = mats()
    spots = [(-43.2, -81.5), (-42.5, -66.0), (-42.45, -50.0), (-42.45, -36.0), (-42.45, -27.0),
             (-55.0, -25.25), (-72.0, -25.25), (-87.0, -25.25), (-97.0, -25.25),
             (-103.6, -23.5), (-74.5, -79.0)]
    src = lamp_src(m)
    for i, (x, y) in enumerate(spots):
        on_path = any(a0 <= x <= a1 and b0 <= y <= b1 for a0, b0, a1, b1 in PATH_RECTS)
        loc = (x, y, GROUND_TOP + (0.02 if on_path else 0.0))
        if i == 0:
            src.location = loc
        else:
            kit.dup(src, loc)
        kit.light("point", (x, y, loc[2] + 3.3), 35, 2700, size=0.08, name="PLAY_庭院灯光", web_role="night_light",
                  label_zh="庭院灯")
    return len(spots)


def build_benches(lo):
    """公园长椅：两只铸铁侧架 + 5 根木条座面和靠背（每张合成一个物体，链接复制）。"""
    m = mats()
    P = []
    for sx in (-0.75, 0.75):
        P.append(bar((sx, 0.22, 0.0), (sx, 0.18, 0.42), 0.05, 0.04, m["dark"], "前腿"))
        P.append(bar((sx, -0.2, 0.0), (sx, -0.16, 0.42), 0.05, 0.04, m["dark"], "后腿"))
        P.append(bar((sx, 0.24, 0.42), (sx, -0.22, 0.42), 0.05, 0.04, m["dark"], "座托"))
        P.append(bar((sx, -0.2, 0.42), (sx, -0.3, 0.85), 0.05, 0.04, m["dark"], "背托"))
        P.append(bar((sx, 0.24, 0.62), (sx, -0.02, 0.62), 0.04, 0.03, m["dark"], "扶手"))
        P.append(bar((sx, 0.2, 0.43), (sx, 0.2, 0.62), 0.035, 0.035, m["dark"], "扶手柱"))
    for q in range(3):
        P.append(kit.beveled_box((1.7, 0.12, 0.035), (0, 0.17 - q * 0.15, 0.455), None, m["wood"], "座条",
                                 width=0.008, segments=1))
    for q in range(2):
        P.append(kit.beveled_box((1.7, 0.035, 0.11), (0, -0.23 - q * 0.03, 0.58 + q * 0.17), (-15, 0, 0), m["wood"],
                                 "背条", width=0.008, segments=1))
    src = join(P, "PLAY_休息凳")
    kit.tag(src, label_zh="休息凳", clickable=True)
    spots = [(-95.0, -22.35, 180), (-80.0, -22.35, 180), (-71.0, -22.35, 180), (-55.6, -13.9, 180),
             (-99.0, -22.2, 180), (-87.0, -22.2, 180)]
    for i, (x, y, r) in enumerate(spots):
        mm = Matrix.Translation((x, y, GROUND_TOP)) @ Matrix.Rotation(math.radians(r), 4, "Z")
        if i == 0:
            src.matrix_world = mm
        else:
            place_m(src, mm)


def build_station_extras(lo):
    """站台入口招牌、身高尺、之字形排队栏杆。"""
    m = mats()
    # 招牌门架：跨在南楼梯脚外（入口）
    y = -76.6
    b0 = snap()
    for x in (-43.95, -42.06):
        kit.cylinder(0.06, 3.1, (x, y, GROUND_TOP), None, m["gate"], "PLAY_招牌柱", segments=10)
    kit.beveled_box((2.0, 0.12, 0.66), (-43.05, y, 2.5), None, m["station_green"], "PLAY_招牌板", anchor="bottom",
                    width=0.04, segments=2)
    for sx in (-1, 1):
        ellipsoid((-43.05 + sx * 0.93, y, 2.83), (0.12, 0.07, 0.12), m["gold"], "PLAY_招牌圆头", 10, 6)
    grab(b0, "PLAY_入口招牌", label_zh="小毛毛虫过山车 入口", clickable=True)
    t = text_mesh("小毛毛虫过山车", 0.245, 0.01, m["eye_w"], "PLAY_招牌字")
    stand_up(t, (-43.05, y - 0.065, 2.72), 0)
    kit.tag(t, float_ok=True, label_zh="小毛毛虫过山车")
    if not lo:
        t2 = text_mesh("小毛毛虫过山车", 0.245, 0.01, m["eye_w"], "PLAY_招牌字背")
        stand_up(t2, (-43.05, y + 0.065, 2.72), 180)
        kit.tag(t2, float_ok=True)
    # 身高尺：彩色刻度立板 + 1.0 m 处横臂 + 文字
    b1 = snap()
    hx, hy = -42.21, -80.35      # 围栏外，横杆朝东（路）
    kit.box((0.06, 0.06, 1.5), (hx, hy, GROUND_TOP), None, m["post"], "PLAY_身高尺柱", anchor="bottom")
    cols = [m["red"], m["yellow"], m["green"], m["blue"]]
    for q in range(12):
        kit.box((0.012, 0.16, 0.1), (hx + 0.036, hy, GROUND_TOP + 0.2 + 0.1 * q), None, cols[q % 4], "PLAY_刻度",
                anchor="bottom")
    kit.box((0.2, 0.05, 0.04), (hx + 0.1, hy, GROUND_TOP + 0.9), None, m["car_red"], "PLAY_一米横臂", anchor="bottom")
    kit.beveled_box((0.03, 0.96, 0.64), (hx + 0.02, hy, GROUND_TOP + 1.5), None, m["white"], "PLAY_身高牌",
                    anchor="bottom", width=0.01)
    for sx_ in (-1, 1):          # 两面红边
        kit.box((0.008, 0.98, 0.05), (hx + 0.02 + sx_ * 0.02, hy, GROUND_TOP + 2.1), None, m["car_red"], "PLAY_身高牌边",
                anchor="bottom")
    grab(b1, "PLAY_身高尺", label_zh="身高尺：0.9 m 以上可乘坐", clickable=True)
    mb_ = PMB.MB()
    bm_ = PMB.tex_mat("身高规则", "board_height.png", rough=0.5)
    z0_, z1_ = GROUND_TOP + 1.52, GROUND_TOP + 2.08
    uv_ = [(0, 0), (1, 0), (1, 1), (0, 1)]
    xw, xe = hx + 0.003, hx + 0.037
    mb_.poly([(xw, hy + 0.45, z0_), (xw, hy - 0.45, z0_), (xw, hy - 0.45, z1_), (xw, hy + 0.45, z1_)], bm_, uv_)
    mb_.poly([(xe, hy - 0.45, z0_), (xe, hy + 0.45, z0_), (xe, hy + 0.45, z1_), (xe, hy - 0.45, z1_)], bm_, uv_)
    mb_.build("PLAY_身高牌字", float_ok=True)
    t4 = text_mesh("0.9m", 0.06, 0.004, m["eye_b"], "PLAY_一米字")
    stand_up(t4, (hx + 0.1, hy - 0.026, GROUND_TOP + 0.95), 0)
    kit.tag(t4, float_ok=True)
    # 之字形排队栏杆（不锈钢立柱 + 两道管），在入口门架南边
    b2 = snap()
    lines = [[(-43.97, -76.9), (-43.97, -79.6), (-42.03, -79.6), (-42.03, -78.2)],
             [(-43.02, -76.9), (-43.02, -78.6)]]
    for ln in lines:
        P = [Vector((p[0], p[1], 0)) for p in ln]
        for a, b in zip(P, P[1:]):
            L = (b - a).length
            k = max(1, int(math.ceil(L / 1.4)))
            for q in range(k + 1):
                p = a.lerp(b, q / k)
                kit.cylinder(0.025, 1.0, (p.x, p.y, GROUND_TOP + 0.02), None, m["steel"], "PLAY_排队立柱", segments=8)
            for zz in (0.55, 1.0):
                rod((a.x, a.y, GROUND_TOP + zz), (b.x, b.y, GROUND_TOP + zz), 0.02, m["steel"], "PLAY_排队横管", 8)
    grab(b2, "PLAY_排队栏杆", label_zh="排队栏杆")

# =========================================================================== 总装
SLIM = (("COASTER_CAR", 0.32), ("PLAY_木马_", 0.4), ("PLAY_站台顶棚", 0.45), ("PLAY_木马顶棚", 0.4), ("PLAY_木马檐板", 0.65),
        ("PLAY_木马中柱", 0.55), ("PLAY_入口门楼", 0.42), ("PLAY_咖啡杯_杯", 0.4), ("PLAY_咖啡杯_茶壶", 0.5), ("PLAY_摩天轮_座舱", 0.5),
        ("PLAY_冰淇淋车", 0.55), ("PLAY_爆米花车", 0.65), ("PLAY_绿雕", 0.32), ("PLAY_气球", 0.55), ("PLAY_迷你城堡", 0.6),
        ("PLAY_休息凳", 0.35), ("PLAY_庭院灯柱", 0.32), ("PLAY_花坛边", 0.35), ("PLAY_阳伞桌椅", 0.55), ("PLAY_支柱", 0.5),
        ("PLAY_链节", 0.6), ("PLAY_过山车安全围栏_柱", 0.5), ("PLAY_游乐场围栏_柱", 0.5), ("PLAY_招牌字", 0.7),
        ("PLAY_排队栏杆", 0.6), ("PLAY_小土丘", 0.6), ("PLAY_长椅小熊", 0.14))


SLIM_HI = (("COASTER_CAR", 0.65), ("PLAY_木马_", 0.77), ("PLAY_木马中柱", 0.8), ("PLAY_站台顶棚", 0.75), ("PLAY_入口门楼", 0.85),
           ("PLAY_咖啡杯_杯", 0.75), ("PLAY_摩天轮_座舱", 0.85), ("PLAY_绿雕", 0.65), ("PLAY_迷你城堡", 0.85), ("PLAY_支柱基础", 0.6),
           ("PLAY_轨下树皮带", 0.5), ("PLAY_花坛边", 0.78), ("PLAY_阳伞桌椅", 0.72), ("PLAY_休息凳", 0.78), ("PLAY_庭院灯柱", 0.8),
           ("PLAY_链节", 0.78), ("PLAY_支柱", 0.84), ("PLAY_爆米花车", 0.74), ("PLAY_气球", 0.78), ("PLAY_长椅小熊", 0.2))


def slim(coll, rules):
    """大件做一次塌边减面（同一网格的实例一起换）。"""
    done = set()
    for o in list(coll.all_objects):
        if o.type != "MESH" or o.data.name in done or o.modifiers:
            continue
        ratio = next((r for pre, r in rules if o.name.startswith(pre)), None)
        if ratio is None:
            continue
        md = o.modifiers.new("slim", "DECIMATE")
        md.ratio = ratio
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        me.validate()
        o.modifiers.remove(md)
        old = o.data
        for u in [u for u in coll.all_objects if u.type == "MESH" and u.data == old]:
            u.data = me
        done.add(me.name)


GUARD_LO = (("PLAY_轨下树皮带", 0.6), ("PLAY_花坛边", 0.75), ("COASTER_CAR", 0.5), ("COASTER_TRACK", 0.5), ("PLAY_木马_", 0.58), ("PLAY_摩天轮_座舱", 0.6), ("PLAY_磁力刹车", 0.65), ("PLAY_休息凳", 0.7),
            ("PLAY_阳伞桌椅", 0.75), ("PLAY_庭院灯柱", 0.75), ("PLAY_轨枕", 0.8), ("PLAY_支柱", 0.75), ("PLAY_入口门楼", 0.8), ("PLAY_站台顶棚", 0.6))
GUARD_HI = (("PLAY_轨下树皮带", 0.7), ("PLAY_花坛边", 0.85), ("PLAY_链节", 0.85), ("PLAY_支柱", 0.85), ("PLAY_售票亭", 0.88),
            ("PLAY_摩天轮_轮盘", 0.9), ("PLAY_爆米花车", 0.85), ("PLAY_入口门楼", 0.9), ("PLAY_轨枕", 0.9),
            ("PLAY_休息凳", 0.85), ("PLAY_木马围栏", 0.9), ("PLAY_树_", 0.85))


def guard(coll, lo):
    """超面就按清单一样样再减，减到上限里为止。"""
    limit = 47800 if lo else 254500
    for rule in (GUARD_LO if lo else GUARD_HI):
        n = kit.stats(coll)["tris_total"]
        if n <= limit:
            break
        slim(coll, (rule,))
        kit.log("超面（%d），再减 %s" % (n, rule[0]))


def build(coll, args, lo=False):
    mats()
    PMB.clear()
    PMB.LOW = lo
    cf = build_coaster(lo)
    cars, s_front = place_train(cf, lo)
    build_station(lo)
    PC.walkway(cf, CO["seg"], lo)
    pts2 = [(p.x, p.y) for p in cf["pts"]]
    fpoly = offset_hull(hull(pts2), CO["fence"]["offset_m"], 20)
    nf1 = run_fence(coaster_fence_paths(fpoly), CO["fence"]["height"], M["fence2"], "PLAY_过山车安全围栏", lo)
    # 游乐场外围栏（东侧留儿童区入口 y -20~-16 和过山车入口 y -80~-52）
    xa, xb, ya, yb = -111.7, -42.3, -99.7, -8.3
    per = [[(xb, -52.0), (xb, -20.0)], [(xb, -16.0), (xb, yb), (xa, yb), (xa, ya), (xb, ya), (xb, -80.0)]]
    nf2 = run_fence(per, PG["fence_h"], M["fence"], "PLAY_游乐场围栏", lo)
    for yy, hinge in ((-20.0, 1), (-16.0, -1)):
        ms_ = mats()
        gl = leaf("PLAY_儿童区门扇", (xb, yy + hinge * 0.03), (xb, yy + hinge * 1.93), GROUND_TOP + 0.08,
                  GROUND_TOP + PG["fence_h"] - 0.02, M["gate"], ms_["dark"], ms_["yellow"])
        hy_ = yy + hinge * 0.03          # 合页在门柱这头
        as_door(gl, (xb, hy_, GROUND_TOP), 90 if hinge > 0 else -90, "儿童区入口门")
        kit.tag(gl, float_ok=True, x_float_reason="门扇挂在门柱上，离地 8 cm", x_hinge=[xb, hy_, GROUND_TOP])
    build_swing(*AT["swing"], lo)
    build_slide_tower(*AT["slide"], lo)
    build_sandpit(*AT["sand"], lo)
    build_trampoline(*AT["tramp"], lo)
    PCR.build(*AT["carousel"], lo)
    PR.ferris(*AT["ferris"], lo)
    PR.teacups(*AT["cups"], lo)
    PF.build(lo)
    gd = PGD.build(cf, fpoly, PATH_RECTS, lo)
    nl = build_lamps(lo)
    build_station_extras(lo)
    build_benches(lo)
    slim(coll, SLIM if lo else SLIM_HI)
    guard(coll, lo)
    kit.log("贴纹理的平色料 %d 种" % PSF.texturize(coll, lo))
    kit.log("园林：花丛 %d，土丘 %d，树 %d；灯柱 %d" % (gd["clumps"], gd["mounds"], gd["trees"], nl))
    return dict(cf=cf, s_front=s_front, fence_panels=(nf1, nf2), plants=gd["clumps"], fence_poly=fpoly)


def export_coaster_json(info):
    cf = info["cf"]
    S, L = arclen(cf["pts"])
    st = CO["station"]
    d = {
        "说明": "PLAY 过山车网页数据。坐标 = 项目坐标（Blender，米，Z 上；three: x, z→y, -y→z）。track 点 = 轨面中心（两轨顶面中点），"
              "按行驶方向排、首尾相接；bank_signed_deg 正 = 向左倾（左轨低）。车厢节点 COASTER_CAR_1..4 原点在车底中心=轨面，"
              "车头朝本地 -Y（glTF +Z）。seg：station/lift/run/brake。",
        "track": [[round(c, 3) for c in p] for p in CO["track"]],
        "bank_deg": CO["bank_deg"],
        "bank_signed_deg": cf["signed"],
        "seg": CO["seg"],
        "speed_mps": CO["speed_mps"],
        "s_m": [round(s, 3) for s in S],
        "length_m": round(L, 2),
        "closed": True,
        "cars": ["COASTER_CAR_%d" % k for k in range(1, N_CARS + 1)],
        "car_spacing_m": CAR_SPACING,
        "car_front_s_m_at_station": info["s_front"],
        "rider_eye_above_rail_m": 1.35,
        "station": {"center": [-46.0, -65.5], "length": 17.0, "width": 2.25, "heading_deg": 90,
                    "heading_zh": "沿 +Y（北）出站；heading_deg 按数学角（+X 为 0、逆时针）", "z": st["platform_z"],
                    "polygon": st["polygon"]},
        "lift_speed_mps": CO["lift_speed_mps"],
        "min_speed_mps": 1.5,
        "max_height": CO["max_height"],
        "crossings": [{"i": a, "j": b, "dz_m": g} for a, b, g in cf["gaps"]],
    }
    p = os.path.join(OUT, "PLAY-coaster.json")
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=0)
    os.replace(p + ".new", p)
    return p


def tri_report(coll, tag):
    """按物体名（去序号）分项统计三角面，打进日志。"""
    import re
    import collections
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    d = collections.Counter()
    for o in coll.all_objects:
        if o.type == "MESH":
            me = o.evaluated_get(dg).data
            d[re.sub(r"(\.\d+|_\d{3})$", "", o.name)] += sum(len(p.vertices) - 2 for p in me.polygons)
    kit.log("%s 分项：%s" % (tag, "；".join("%s %d" % kv for kv in d.most_common(18))))


def views():
    return [("入口看进去_眼高1.1", (-42.7, -17.9, 1.13), (-60.0, -18.9, 3.25), 19.5),
            ("游乐场小过山车", (-38, -80, 3.0), (-76, -63, 4), 24.0),
            ("旋转木马", (-50.8, -17.3, 1.5), (-58.5, -19.6, 2.55), 27.0),
            ("车厢和站台", (-43.5, -68.8, 2.45), (-46.3, -62.4, 1.55), 28.0),
            ("儿童区回望站台", (-66.0, -22.0, 1.6), (-45.5, -60.0, 2.6), 26.0),
            ("车上看花海", (-60.0, -37.0, 8.8), (-64.0, -56.0, 2.0), 22.0),
            ("鸟瞰_全场", (-20.0, -120.0, 60.0), (-77.0, -55.0, 0.0), 28.0)]


def main():
    args = kit.parse_args([("code", CODE), ("views", ""), ("draft", "")])
    code = args.code
    kit.reset_scene()
    M.clear()
    coll = kit.use(kit.collection(code))
    if args.draft == "mobile":          # 只出手机版正式件（机器忙时两档分开跑）
        mobile(code, coll, args)
        return
    lo = args.draft == "lo"
    info = build(coll, args, lo=lo)
    tri_report(coll, "手机" if lo else "桌面")
    want = [v for v in args.views.split(",") if v]
    vs = [v for v in views() if not want or any(w in v[0] for w in want)]
    if args.draft and args.draft != "desktop":
        # 只出小样：不动正式 blend/glb
        kit.tag_all(coll, module=code)
        st = kit.stats(coll)
        kit.log("小样三角面 %d，物体 %d" % (st["tris_total"], st["objects"]))
        kit.save_blend(os.path.join(OUT, "PLAY-草稿%s.blend" % ("-lo" if lo else "")))
        for nm, loc, tgt, lens in (vs if want else []):
            kit.qa_render(os.path.join(ROOT, "qa", "modules", code, "r5", "草_" + nm + ".png"), loc, tgt, lens,
                          "BLENDER_EEVEE", world="day", res=(1280, 720))
        return
    jp = export_coaster_json(info)
    kit.log("过山车数据：%s；支柱 %d；围栏片 %s" % (jp, len(info["cf"]["supports"]), info["fence_panels"]))
    st = kit.finish(code, coll, args, views=vs, qa_dir=os.path.join(ROOT, "qa", "modules", code, "r5"))
    if st["zone_check"].get("outside"):
        print("越界物体：", [o["name"] for o in st["zone_check"]["outside"]][:20])
    if st["floating"]:
        print("悬空物体：", st["floating"][:20])
    if args.draft == "desktop":
        return
    # ---- 手机版：重建低面版
    kit.reset_scene()
    M.clear()
    mobile(code, kit.use(kit.collection(code)), args)


def mobile(code, coll2, args):
    build(coll2, args, lo=True)
    kit.tag_all(coll2, module=code)
    tri_report(coll2, "手机")
    for img in bpy.data.images:          # 手机版贴图减半
        if img.size[0] > 512:
            img.scale(img.size[0] // 2, img.size[1] // 2)
    st2 = kit.stats(coll2)
    gp = kit.export_glb(os.path.join(OUT, code + "-手机.glb"), coll2, root=code)
    st2["glb"] = gp
    with open(os.path.join(OUT, code + "-手机.stats.json"), "w", encoding="utf-8") as f:
        json.dump(st2, f, ensure_ascii=False, indent=1)
    kit.log("手机版三角面 %d" % st2["tris_total"])


if __name__ == "__main__":
    main()

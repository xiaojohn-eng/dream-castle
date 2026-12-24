# -*- coding: utf-8 -*-
"""
KID.py —— 梦想城堡别墅 · 孩子的圆明园房（第 2 版建模，第 2 波）

范围：F2_KID 小设计师的圆明园房、F2_KID_BATH 孩子卫生间、F2_KID_TOWER 藏宝阁（东南角塔），
以及改动：T_SE 内腔到 z 12.1 的塔尖秘密基地。只做饰面、吊顶、家具、灯；墙、窗、楼板归外壳。

跑法：
  nice -n 10 python3 "ROOT/blender/modules/KID_tex.py"        # 先出自绘贴图图集（一次）
  python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/KID.py" -- [--quick] [--no-export] [--no-render]
产物：blender/out/KID.blend .glb KID-手机.glb KID.stats.json KID.自查.json；检查图 qa/modules/KID/
颜色：孩子说不要绿色系，主色朱红、金、汉白玉白、深色木、群青蓝；绿色不用。
"""
import json
import math
import os
import random
import sys
import time

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy      # noqa: E402
import bmesh    # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import plan     # noqa: E402

CODE = "KID"
NAME_ZH = "孩子的圆明园房"
Z0 = 4.95          # 二层面层顶
ZS = 4.92          # 二层结构板顶
ZC = 8.75          # 吊顶底
ZB = 9.18          # 秘密基地面层顶（屋面结构板顶 9.15 + 0.03）
ZB_TOP = 12.1      # 改动：塔内腔上限（托架环下）
TC = Vector((24.0, 0.0))     # 东南角塔圆心
TRI = 3.2                     # 塔内皮半径（中线 3.5 − 墙厚一半 0.3）
SC = Vector((25.056, -1.580))  # 小旋梯圆心（改动 洞心）
SR = 0.8                      # 小旋梯外半径
ATLAS = os.path.join(ROOT, "blender", "out", "KID_tex", "KID_图集.jpg")
INS = 3.0 / 2048.0
RECT = {"壁画": (0, 0.0625, 1, 0.5), "灰砖": (0, 0, 1, 0.0625), "青花砖": (0, 0.5, 0.25, 0.75), "圆光": (0.25, 0.5, 0.5, 0.75),
        "彩画带": (0.5, 0.5, 1, 0.75), "地毯": (0, 0.75, 0.5, 1), "天花": (0.5, 0.75, 0.75, 1),
        "钟面": (0.75, 0.75, 1, 1)}
ROOM, BATH, TOWER = "F2_KID", "F2_KID_BATH", "F2_KID_TOWER"
COLL = None
M = {}
rnd = random.Random(20261222)
LOW = False        # True = 手机版（第二遍重建：段数减半、去回纹、宝贝少放、玩偶减面）


def sg(n):
    """圆的段数：大圆件（20 段以上）两档一样、不少于 36；小件手机版减半（最少 6）。"""
    if n >= 20:
        return max(36, n)
    return max(6, int(round(n * (0.5 if LOW else 1.0))))


_LOWMESH = {}


def place(aid, *a, **kw):
    """kit.place；手机版把素材减到约 35%（同一素材共用一份减面网格，实例化不丢）。"""
    o = kit.place(aid, *a, **kw)
    if LOW and o.type == "MESH":
        if aid in _LOWMESH:
            o.data = _LOWMESH[aid]
        else:
            nt = sum(len(p.vertices) - 2 for p in o.data.polygons)
            decimate_to(o, max(200, int(nt * 0.35)))
            _LOWMESH[aid] = o.data
    return o


# =========================================================================== 材质
def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def silk(name, hexc, rough=0.42, sheen=0.6):
    m = mat.paint(hexc, rough, name=name)
    b = _bsdf(m)
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Sheen Roughness"].default_value = 0.35
    b.inputs["Sheen Tint"].default_value = mat.hex2lin(hexc)
    return m


def glow(name, hexc, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    b = _bsdf(m)
    c = mat.hex2lin(hexc)
    b.inputs["Base Color"].default_value = c
    b.inputs["Emission Color"].default_value = c
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Roughness"].default_value = 0.6
    m["web_role"] = "lamp"
    return m


def atlas_mat(name, rough, coat=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = _bsdf(m)
    img = bpy.data.images.load(ATLAS, check_existing=True)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
        b.inputs["Sheen Tint"].default_value = (0.10, 0.08, 0.07, 1.0)
    return m


def plush_mat(key, hexc, sheen_hex=None):
    """毛绒：复制库里的「毛绒布」（法线/粗糙度贴图保留，绒感），底色改成常数色，开 sheen（细绒光泽）。"""
    nm = "KID_毛绒_" + key
    if nm in bpy.data.materials:
        return bpy.data.materials[nm]
    m = mat.get("毛绒布").copy()
    m.name = nm
    nt = m.node_tree
    b = _bsdf(m)
    for l in list(b.inputs["Base Color"].links):
        nt.links.remove(l)
    b.inputs["Base Color"].default_value = mat.hex2lin(hexc)
    b.inputs["Sheen Weight"].default_value = 1.0
    b.inputs["Sheen Roughness"].default_value = 0.45
    b.inputs["Sheen Tint"].default_value = mat.hex2lin(sheen_hex or "#FFFFFF")
    return m


def build_mats():
    M["朱红"] = mat.paint("#9B2A21", 0.3, name="KID_朱红漆", coat=0.6)
    M["枣红"] = mat.paint("#7E2C1E", 0.35, name="KID_枣红漆", coat=0.4)
    M["金"] = mat.get("金属_金色_亮")
    M["铜"] = mat.get("黄铜_拉丝")
    M["群青"] = mat.paint("#1F357E", 0.45, name="KID_群青漆", coat=0.3)
    M["石青"] = mat.paint("#4A74B8", 0.5, name="KID_石青漆")
    M["汉白玉"] = mat.paint("#E9E3D7", 0.42, name="KID_汉白玉")
    M["墙"] = mat.get("乳胶漆_米白")
    M["木"] = mat.get("胡桃木_深")
    M["灰砖"] = mat.paint("#7C8084", 0.88, name="KID_灰砖")
    M["顶"] = mat.paint("#E6E0D3", 0.88, name="KID_天花白")
    M["黑"] = mat.paint("#120E0C", 0.25, name="KID_黑漆", coat=0.6)
    M["瓷白"] = mat.paint("#F2F2EF", 0.1, name="KID_白瓷", coat=0.8)
    M["钴蓝"] = mat.paint("#1D3A93", 0.1, name="KID_钴蓝釉", coat=0.8)
    M["地砖"] = mat.paint("#D6D2CA", 0.6, name="KID_防滑地砖")
    M["缝"] = mat.paint("#9E9A93", 0.9, name="KID_砖缝")
    M["床垫"] = silk("KID_床垫布", "#F4EFE4", 0.85, 0.0)
    M["被"] = silk("KID_群青缎被", "#263F8E")
    M["枕"] = silk("KID_朱红缎枕", "#B0302A")
    M["垫"] = silk("KID_香槟金缎", "#C9A45A")
    M["玻璃"] = mat.get("玻璃_清")
    M["镜"] = mat.get("镜面")
    M["眼"] = mat.paint("#120E0E", 0.38, name="KID_玩偶绣眼", coat=0.3)
    M["灯罩红"] = glow("KID_宫灯红绸灯罩", "#E0502E", 3.0)     # v4c：名字带「灯罩」，出图材质替换表让它不挡光
    M["灯罩暖"] = glow("KID_灯罩暖白", "#FFD9A0", 4.0)
    M["灯珠暗"] = glow("KID_生肖灯珠_暗", "#E8B860", 0.4)
    M["灯珠亮"] = glow("KID_生肖灯珠_亮", "#FFD27A", 12.0)
    M["星"] = glow("KID_星星灯", "#FFF1C8", 6.0)
    M["灯带"] = glow("KID_藻井灯带", "#FFD7A0", 5.0)
    M["壁画"] = atlas_mat("KID_图集_壁画", 0.75)
    M["彩画"] = atlas_mat("KID_图集_彩画", 0.62)
    M["青花"] = atlas_mat("KID_图集_青花砖", 0.12, coat=0.8)
    M["地毯"] = atlas_mat("KID_图集_云纹地毯", 0.95, sheen=0.0)
    M["钟面"] = atlas_mat("KID_图集_钟面", 0.3, coat=0.5)
    M["灰砖纹"] = atlas_mat("KID_图集_灰砖", 0.88)
    M["纱"] = mat.paint("#F6EBD2", 0.6, name="KID_金纱幔")
    _bsdf(M["纱"]).inputs["Alpha"].default_value = 0.35
    _bsdf(M["纱"]).inputs["Sheen Weight"].default_value = 0.0
    if hasattr(M["纱"], "surface_render_method"):
        M["纱"].surface_render_method = "BLENDED"
    M["腮红"] = mat.paint("#F2A0A8", 0.8, name="KID_玩偶腮红")
    M["眼光"] = mat.paint("#FFFFFF", 0.4, name="KID_玩偶眼光")
    KID_v5.mats()      # 第 5 版的贴图料子
    M["花梨浅"] = mat.paint("#C27E4C", 0.4, name="KID5_花梨浅漆", coat=0.25)


# =========================================================================== 网格小工具
def V2(p):
    return Vector((float(p[0]), float(p[1])))


class MB:
    """合并网格：多个盒子/圆柱/球/贴图四边形合成一个物体（多材质），UV 用米制平面投影或图集。"""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def _finish_geom(self, verts, m):
        idx = self.mi(m)
        faces = set()
        for v in verts:
            faces.update(v.link_faces)
        for f in faces:
            f.material_index = idx
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for lp in f.loops:
                co = lp.vert.co
                if ax == 2:
                    lp[self.uv].uv = (co.x, co.y)
                elif ax == 0:
                    lp[self.uv].uv = (co.y, co.z)
                else:
                    lp[self.uv].uv = (co.x, co.z)

    def box(self, c, size, rotz=0.0, m=None, rot=None):
        R = rot if rot is not None else Matrix.Rotation(math.radians(rotz), 4, "Z")
        mt = Matrix.Translation(Vector(c)) @ R @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mt)
        self.bm.normal_update()
        self._finish_geom(res["verts"], m)

    def seg(self, p0, p1, w, d, m, up=(0, 0, 1)):
        """两点之间的方棍（截面 w×d）。"""
        p0, p1 = Vector(p0), Vector(p1)
        ax = p1 - p0
        L = ax.length
        if L < 1e-5:
            return
        z = ax.normalized()
        upv = Vector(up)
        if abs(z.dot(upv)) > 0.95:
            upv = Vector((1, 0, 0))
        x = upv.cross(z).normalized()
        y = z.cross(x)
        R = Matrix((x, y, z)).transposed().to_4x4()
        self.box((p0 + p1) / 2, (w, d, L), m=m, rot=R)

    def cyl(self, c, r, h, m, seg=16, r2=None, rot=None):
        R = rot if rot is not None else Matrix.Identity(4)
        mt = Matrix.Translation(Vector(c)) @ R @ Matrix.Translation((0, 0, h / 2))
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=sg(seg), radius1=r,
                                    radius2=r if r2 is None else r2, depth=h, matrix=mt)
        self.bm.normal_update()
        self._finish_geom(res["verts"], m)

    def sphere(self, c, r, m, u=12, v=8, scale=(1, 1, 1)):
        mt = Matrix.Translation(Vector(c)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=sg(u), v_segments=max(4, sg(v)), radius=r, matrix=mt)
        self.bm.normal_update()
        self._finish_geom(res["verts"], m)

    def quad(self, pts, rect, m, uvs=None):
        """贴图四边形：pts = 左下、右下、右上、左上（从正面看，逆时针 → 法线朝看的人）；rect = 图集区域。"""
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = self.mi(m)
        if uvs is None:
            u0, v0, u1, v1 = rect
            u0 += INS
            v0 += INS
            u1 -= INS
            v1 -= INS
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for lp, uv in zip(f.loops, uvs):
            lp[self.uv].uv = uv

    def poly(self, pts, m, rect=None):
        """平面多边形一面（法线按点序），UV 平面投影。"""
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        f = self.bm.faces.new(vs)
        self.bm.normal_update()
        self._finish_geom(vs, m)
        return f

    def empty(self):
        return len(self.bm.verts) == 0

    def obj(self, name, origin=None, smooth=False, **tags):
        if self.empty():
            self.bm.free()
            return None
        if origin is not None:
            bmesh.ops.translate(self.bm, verts=self.bm.verts, vec=-Vector(origin))
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.validate()
        for m in self.mats:
            me.materials.append(m)
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        o = bpy.data.objects.new(name, me)
        COLL.objects.link(o)
        if origin is not None:
            o.location = Vector(origin)
        if tags:
            kit.tag(o, **tags)
        return o


def frame_from(d2, n2):
    """墙面局部标架：x = 沿墙 d，y = 朝房间 n，z = 上。"""
    d = Vector((d2.x, d2.y, 0))
    n = Vector((n2.x, n2.y, 0))
    return d, n, Vector((0, 0, 1))


def wpt(a, d, n, s, off, z):
    return Vector((a.x + d.x * s + n.x * off, a.y + d.y * s + n.y * off, z))


def plane_extrude(poly_sz, a, d2, n2, off0, off1, m, name, **tags):
    """墙面上的平板：poly_sz = [(沿墙 s, 高 z)...]（世界 z），从墙面 a 点起，厚度沿 n 从 off0 到 off1。"""
    o = kit.extrude_polygon([(p[0], p[1]) for p in poly_sz], 0.0, off1 - off0, m, name)
    me = o.data
    loc = o.location.copy()
    d, n, up = frame_from(d2, n2)
    A = Vector((a.x, a.y, 0)) + n * off0
    for v in me.vertices:
        s, zz, t = v.co.x + loc.x, v.co.y + loc.y, v.co.z + loc.z
        v.co = A + d * s + up * zz + n * t
    o.location = (0, 0, 0)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    kit.uv_world_box(o)
    if tags:
        kit.tag(o, **tags)
    return o


# =========================================================================== 房间面（内皮）
def room_faces(room_id):
    """房间每条边：内皮两端点 a、b，方向 d，朝房间法线 n，墙厚 th，洞口 [(s 中心, 宽, z0, z1, shape, id)]。"""
    r = plan.room(room_id)
    poly = [V2(p) for p in r["polygon"]]
    n = len(poly)
    area = sum(poly[i].x * poly[(i + 1) % n].y - poly[(i + 1) % n].x * poly[i].y for i in range(n))
    ccw = area > 0
    walls = plan.walls("F2")
    edges = []
    for i in range(n):
        p0, p1 = poly[i], poly[(i + 1) % n]
        d = (p1 - p0)
        L = d.length
        d.normalize()
        left = Vector((-d.y, d.x))
        nin = left if ccw else -left
        th = None
        ops = []
        for w in walls:
            q0, q1 = V2(w["p0"]), V2(w["p1"])
            if abs((q0 - p0).dot(left)) < 0.03 and abs((q1 - p0).dot(left)) < 0.03:
                s0, s1 = (q0 - p0).dot(d), (q1 - p0).dot(d)
                if min(s0, s1) < L - 0.02 and max(s0, s1) > 0.02:
                    th = max(th or 0, float(w["thickness"]))
                    for op in plan.openings(wall_id=w["id"]):
                        c = q0 + (q1 - q0).normalized() * float(op["center_offset"])
                        sill = float(op.get("sill") or 0.0)
                        ops.append(dict(s=(c - p0).dot(d), w=float(op["width"]), z0=Z0 + sill,
                                        z1=Z0 + sill + float(op["height"]), shape=op.get("shape", "rect"),
                                        id=op["id"], kind=op.get("kind")))
        edges.append(dict(p0=p0, p1=p1, d=d, n=nin, th=th or 0.2, ops=ops))
    # 内皮顶点：相邻两条偏移线求交
    inner = []
    for i in range(n):
        e0, e1 = edges[i - 1], edges[i]
        a0 = e0["p0"] + e0["n"] * (e0["th"] / 2)
        a1 = e1["p0"] + e1["n"] * (e1["th"] / 2)
        d0, d1 = e0["d"], e1["d"]
        den = d0.x * d1.y - d0.y * d1.x
        if abs(den) < 1e-6:
            inner.append(a1)
        else:
            t = ((a1.x - a0.x) * d1.y - (a1.y - a0.y) * d1.x) / den
            inner.append(a0 + d0 * t)
    faces = []
    for i in range(n):
        e = edges[i]
        a, b = inner[i], inner[(i + 1) % n]
        L = (b - a).length
        base = e["p0"] + e["n"] * (e["th"] / 2)
        shift = (a - base).dot(e["d"])
        ops = [dict(o, s=o["s"] - shift) for o in e["ops"]]
        faces.append(dict(a=a, b=b, L=L, d=e["d"], n=e["n"], th=e["th"], ops=ops, idx=i))
    return faces, inner


def free_rects(face, zb0, zb1, pad=0.0):
    """面上 [zb0, zb1] 高度带里，不被洞口占的矩形 [(s0, s1, z0, z1)]。"""
    L = face["L"]
    cuts = {0.0, L}
    ops = []
    for o in face["ops"]:
        w = o["w"] + (0.36 if o["shape"] == "round" else 0.0) + 2 * pad
        s0, s1 = max(0.0, o["s"] - w / 2), min(L, o["s"] + w / 2)
        if s1 <= 0 or s0 >= L:
            continue
        z0 = o["z0"] - (0.1 if o["shape"] == "round" else 0.0)
        z1 = o["z1"] + (0.18 if o["shape"] == "round" else 0.0)
        ops.append((s0, s1, z0, z1))
        cuts.update((s0, s1))
    cs = sorted(cuts)
    out = []
    for sa, sb in zip(cs[:-1], cs[1:]):
        if sb - sa < 0.005:
            continue
        mid = (sa + sb) / 2
        hit = [o for o in ops if o[0] < mid < o[1]]
        if not hit:
            out.append((sa, sb, zb0, zb1))
            continue
        o = hit[0]
        if o[2] > zb0 + 0.005:
            out.append((sa, sb, zb0, min(zb1, o[2])))
        if o[3] < zb1 - 0.005:
            out.append((sa, sb, max(zb0, o[3]), zb1))
    return [r for r in out if r[3] - r[2] > 0.005]


def rect_box(mb, face, s0, s1, off0, off1, z0, z1, m):
    a, d, n = face["a"], face["d"], face["n"]
    c = wpt(a, d, n, (s0 + s1) / 2, (off0 + off1) / 2, (z0 + z1) / 2)
    mb.box(c, (s1 - s0, off1 - off0, z1 - z0), math.degrees(math.atan2(d.y, d.x)), m)


def frieze_quads(mb, face, s0, s1, z0, z1, off, unit):
    """彩画带：沿墙每 unit 米一个图集单元。"""
    a, d, n = face["a"], face["d"], face["n"]
    u0, v0, u1, v1 = RECT["彩画带"]
    s = s0
    while s < s1 - 0.01:
        e = min(s1, s + unit)
        fr = (e - s) / unit
        uu1 = u0 + INS + (u1 - u0 - 2 * INS) * fr
        uvs = [(u0 + INS, v0 + INS), (uu1, v0 + INS), (uu1, v1 - INS), (u0 + INS, v1 - INS)]
        # 从房间里看：右手方向 = -d×... 用点序保证法线朝 n
        p = [wpt(a, d, n, s, off, z0), wpt(a, d, n, e, off, z0), wpt(a, d, n, e, off, z1), wpt(a, d, n, s, off, z1)]
        nrm = (p[1] - p[0]).cross(p[3] - p[0])
        if nrm.dot(Vector((n.x, n.y, 0))) < 0:
            p = [p[1], p[0], p[3], p[2]]
        mb.quad(p, None, M["彩画"], uvs=uvs)
        s = e


# =========================================================================== 1. 地面、墙面、吊顶
def finishes():
    for rid in (ROOM, BATH, TOWER):
        faces, inner = room_faces(rid)
        poly = [(p.x, p.y) for p in inner]
        # ---- 地面面层（0.03，顶 = 4.95）
        if rid == BATH:
            g = kit.polygon_floor(poly, Z0 - 0.002, 0.028, M["缝"], "KID_卫_地面砖缝")
            kit.tag(g, role="floor", room=rid, collide=True)
            mb = MB()
            xs = [p[0] for p in poly]
            ys = [p[1] for p in poly]
            x, t = min(xs), (0.6 if LOW else 0.3)
            while x < max(xs) - 0.01:
                y = min(ys)
                while y < max(ys) - 0.01:
                    x1, y1 = min(max(xs), x + t) - 0.003, min(max(ys), y + t) - 0.003
                    mb.poly([(x + 0.003, y + 0.003, Z0), (x1, y + 0.003, Z0), (x1, y1, Z0), (x + 0.003, y1, Z0)], M["地砖"])
                    y += t
                x += t
            mb.obj("KID_卫_地面防滑砖", role="floor", room=rid, collide=True)
        else:
            g = kit.polygon_floor(poly, Z0, 0.03, M["木"], "KID_地面_" + rid)
            kit.tag(g, role="floor", room=rid, collide=True, label_zh="深色木地板")
        # ---- 吊顶
        holes = [[(SC.x + 0.95 * math.cos(a), SC.y + 0.95 * math.sin(a)) for a in
                  [2 * math.pi * k / 32 for k in range(32)]]] if rid == TOWER else None
        c = kit.polygon_floor(poly, ZC + 0.02, 0.02, M["顶"], "KID_吊顶_" + rid, holes=holes)
        kit.tag(c, role="ceiling", room=rid)
        # ---- 墙面饰面（0.02，从结构面起贴）
        mb = MB()
        deco = MB()
        for f in faces:
            round_ops = [o for o in f["ops"] if o["shape"] == "round"]
            if round_ops:
                moon_face(f, round_ops[0])
            else:
                for (s0, s1, z0, z1) in free_rects(f, Z0, ZC):
                    rect_box(mb, f, s0, s1, 0.0, 0.02, z0, z1, M["墙"])
            if rid == BATH:
                tiles(deco, f)
            else:
                wainscot(deco, f, rid)
                # 彩画带 + 金线
                for (fs0, fs1, fz0, fz1) in free_rects(f, 8.30, ZC):      # v5：金龙和玺梁（8.30~8.75）
                    frieze_quads(deco, f, fs0, fs1, fz0, fz1, 0.0215, 2.4)
        mb.obj("KID_墙面饰面_" + rid, role="wall", room=rid)
        deco.obj("KID_护墙彩画_" + rid, role="wall_mounted", room=rid)
    # ---- 门槛石（卫生间门、暗门、月洞门）
    mb = MB()
    mb.box((18.25, 3.5, Z0 - 0.015), (0.9, 0.2, 0.03), 0, M["汉白玉"])
    mb.box((22.25, 3.5, Z0 - 0.015), (1.0, 0.2, 0.03), 0, M["木"])
    mb.box((19.5, 10.95, Z0 - 0.015), (0.5, 0.1, 0.03), 0, M["汉白玉"])
    mb.obj("KID_门槛石", role="floor", room=ROOM)


def moon_face(f, op):
    """月洞门那面墙：饰面板留出圆洞（C 形外轮廓），外加灰砖框和洞口内衬。白墙正圆 + 灰砖框。"""
    a, d, n = f["a"], f["d"], f["n"]
    sc = op["s"]
    zc = ZS + 1.0
    r_in, r_out = 1.0, 1.18

    def arc(r, a0, a1, k=48):
        return [(sc + r * math.cos(math.radians(a0 + (a1 - a0) * i / k)), zc + r * math.sin(math.radians(a0 + (a1 - a0) * i / k)))
                for i in range(k + 1)]
    dz = Z0 - zc
    bi = math.degrees(math.atan2(dz, -math.sqrt(r_in ** 2 - dz ** 2)))      # 左下交点角
    bo = math.degrees(math.atan2(dz, -math.sqrt(r_out ** 2 - dz ** 2)))
    # 饰面板
    left = arc(r_in, 360 + bi, 180 + (180 - (360 + bi)) + 180 - 180)  # 占位，下面重算
    a_l = 360 + bi            # 约 256°（左下）
    a_r = -(a_l - 180) + 0    # 约 -76°（右下）
    a_r = 180 - a_l           # 右下 = 180 − 左下
    left = arc(r_in, a_l, a_r)
    poly = [(0.0, Z0)] + left + [(f["L"], Z0), (f["L"], ZC), (0.0, ZC)]
    plane_extrude(poly, a, d, n, 0.0, 0.02, M["墙"], "KID_北墙饰面_月洞门", role="wall", room=ROOM)
    # 灰砖框（C 形环）
    ao_l = 360 + bo
    ao_r = 180 - ao_l
    ring = arc(r_out, ao_l, ao_r) + list(reversed(arc(r_in, a_l, a_r)))
    plane_extrude(ring, a, d, n, 0.02, 0.05, M["灰砖"], "KID_月洞门灰砖框", role="trim", room=ROOM,
                  label_zh="月洞门（白墙正圆 + 灰砖框）", clickable=True)
    # 汉白玉细线圈
    ring2 = arc(r_out + 0.035, ao_l - 0.5, ao_r + 0.5) + list(reversed(arc(r_out, ao_l, ao_r)))
    plane_extrude(ring2, a, d, n, 0.02, 0.06, M["汉白玉"], "KID_月洞门白线", role="trim", room=ROOM)
    # 灰砖面（图集灰砖带沿圆弧展开：u = 弧长，v = 径向）+ 洞口内衬（从饰面到墙中线）
    mb = MB()
    u0, v0, u1, v1 = RECT["灰砖"]
    K = 64
    po = arc(r_out, ao_l, ao_r, K)
    pi_ = arc(r_in, a_l, a_r, K)
    nvec = Vector((n.x, n.y, 0))
    for i in range(K):
        ta, tb = i / K, (i + 1) / K
        p = [wpt(a, d, n, pi_[i][0], 0.0505, pi_[i][1]), wpt(a, d, n, pi_[i + 1][0], 0.0505, pi_[i + 1][1]),
             wpt(a, d, n, po[i + 1][0], 0.0505, po[i + 1][1]), wpt(a, d, n, po[i][0], 0.0505, po[i][1])]
        uvs = [(u0 + (u1 - u0) * ta, v0 + INS), (u0 + (u1 - u0) * tb, v0 + INS),
               (u0 + (u1 - u0) * tb, v0 + (v1 - v0) * 0.45), (u0 + (u1 - u0) * ta, v0 + (v1 - v0) * 0.45)]
        if (p[1] - p[0]).cross(p[3] - p[0]).dot(nvec) < 0:
            p = [p[1], p[0], p[3], p[2]]
            uvs = [uvs[1], uvs[0], uvs[3], uvs[2]]
        mb.quad(p, None, M["灰砖纹"], uvs=uvs)
    pts = arc(r_in - 0.012, a_l, a_r, K)
    t_wall = f["th"] / 2 + 0.0
    cen = wpt(a, d, n, sc, 0.0, zc)
    for i in range(K):
        (s0, z0), (s1, z1) = pts[i], pts[i + 1]
        ta, tb = i / K, (i + 1) / K
        p = [wpt(a, d, n, s0, 0.0, z0), wpt(a, d, n, s1, 0.0, z1), wpt(a, d, n, s1, -t_wall, z1), wpt(a, d, n, s0, -t_wall, z0)]
        vt = v0 + (v1 - v0) * (t_wall / 0.4)
        uvs = [(u0 + (u1 - u0) * ta, v0 + INS), (u0 + (u1 - u0) * tb, v0 + INS), (u0 + (u1 - u0) * tb, vt), (u0 + (u1 - u0) * ta, vt)]
        nrm = (p[1] - p[0]).cross(p[3] - p[0])
        mid = (p[0] + p[2]) / 2
        if nrm.dot(cen - mid) < 0:
            p = [p[1], p[0], p[3], p[2]]
            uvs = [uvs[1], uvs[0], uvs[3], uvs[2]]
        mb.quad(p, None, M["灰砖纹"], uvs=uvs)
    mb.obj("KID_月洞门灰砖面和内衬", role="trim", room=ROOM)


def wainscot(mb, f, rid):
    """深色木护墙板 0.9 m + 朱红压顶 + 枣红踢脚 + 竖向分格。"""
    for (s0, s1, z0, z1) in free_rects(f, Z0, Z0 + 0.9, pad=0.0):
        rect_box(mb, f, s0, s1, 0.02, 0.034, z0, z1, M["木"])
        if LOW:
            continue           # 手机版：护墙板只留一块板
        if z1 - z0 > 0.3:
            rect_box(mb, f, s0, s1, 0.02, 0.048, z1 - 0.035, z1, M["朱红"])
            rect_box(mb, f, s0, s1, 0.034, 0.038, z1 - 0.05, z1 - 0.042, M["金"])
        rect_box(mb, f, s0, s1, 0.02, 0.044, z0, z0 + min(0.12, z1 - z0), M["枣红"])
        k = 1 if LOW else max(1, int((s1 - s0) / 0.6))
        for i in range(1, k):
            s = s0 + (s1 - s0) * i / k
            if z1 - z0 > 0.3:
                rect_box(mb, f, s - 0.022, s + 0.022, 0.034, 0.042, z0 + 0.12, z1 - 0.035, M["木"])


def tiles(mb, f):
    """卫生间青花瓷砖墙裙 1.5 m（15 cm 一块，每块一格图集）+ 钴蓝压条；上面白墙。手机版 30 cm 一格。"""
    t = 0.3 if LOW else 0.15
    u0, v0, u1, v1 = RECT["青花砖"]
    for (s0, s1, z0, z1) in free_rects(f, Z0, Z0 + 1.5):
        s = s0
        while s < s1 - 0.004:
            e = min(s1, s + t)
            z = z0
            while z < z1 - 0.004:
                zt = min(z1, z + t)
                fu = (e - s) / t
                fv = (zt - z) / t
                uvs = [(u0 + INS, v0 + INS), (u0 + INS + (u1 - u0 - 2 * INS) * fu, v0 + INS),
                       (u0 + INS + (u1 - u0 - 2 * INS) * fu, v0 + INS + (v1 - v0 - 2 * INS) * fv),
                       (u0 + INS, v0 + INS + (v1 - v0 - 2 * INS) * fv)]
                a, d, n = f["a"], f["d"], f["n"]
                p = [wpt(a, d, n, s, 0.0215, z), wpt(a, d, n, e, 0.0215, z), wpt(a, d, n, e, 0.0215, zt), wpt(a, d, n, s, 0.0215, zt)]
                nrm = (p[1] - p[0]).cross(p[3] - p[0])
                if nrm.dot(Vector((n.x, n.y, 0))) < 0:
                    p = [p[1], p[0], p[3], p[2]]
                    uvs = [uvs[1], uvs[0], uvs[3], uvs[2]]
                mb.quad(p, None, M["青花"], uvs=uvs)
                z = zt
            s = e
        if z1 >= Z0 + 1.49:
            rect_box(mb, f, s0, s1, 0.02, 0.04, Z0 + 1.5, Z0 + 1.53, M["钴蓝"])


# =========================================================================== 2. 柱子、藻井
def columns():
    """朱红圆柱（半嵌墙）：汉白玉柱础、金色柱头箍、金雀替。"""
    mb = MB()
    pts = [(23.56, 10.76), (18.12, 10.76), (20.88, 10.76), (20.36, 3.74)]
    for x, y in pts:
        mb.cyl((x, y, Z0), 0.15, 0.08, M["汉白玉"], 20, r2=0.13)
        mb.cyl((x, y, Z0 + 0.08), 0.115, 8.445 - Z0 - 0.08, M["朱红"], 36)
        mb.cyl((x, y, 8.30), 0.125, 0.05, M["金"], 24)
        mb.cyl((x, y, 8.38), 0.125, 0.065, M["群青"], 24)
    mb.obj("KID_朱红柱", role="column", room=ROOM, label_zh="朱红柱（金箍）")


V4C = []      # v4c：[(灯, 改前 (瓦, 位置, 色温) 或 None=新加)]，出 C12 改前改后对比时临时换回
_SWAP = {}


def put_light(name, loc, w, k, size, room, old=None):
    """v4c 真光源：点光（网页 glb 只认点光、聚光，出图和网页同一套）。都放在灯罩、宫灯外面或下沿下面，不被罩子包死。"""
    o = kit.light("point", loc, w, k, size=size, name=name, room=room)
    V4C.append((o, old))
    return o


def swap_lights(before):
    """before=True：v4c 改过的灯换回 v4b 的瓦数、位置、色温，新加的灯关掉；False：换回 v4c。只给对比出图用。"""
    for o, old in V4C:
        if o.name not in bpy.data.objects:
            continue
        if before:
            if o.name in _SWAP:
                continue
            _SWAP[o.name] = (o.data.energy, o.location.copy(), tuple(o.data.color))
            if old is None:
                o.hide_render = True
            else:
                o.data.energy, o.location, o.data.color = old[0], Vector(old[1]), mat.kelvin_rgb(old[2])
        elif o.name in _SWAP:
            e, l, c = _SWAP.pop(o.name)
            o.data.energy, o.location, o.data.color = e, l, c
            o.hide_render = False
    bpy.context.view_layer.update()


def mean_luma(path):
    """整张图平均亮度（0–1，按显示值 0.2126R + 0.7152G + 0.0722B）。"""
    import numpy as np
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(-1, 4)
    v = float((0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]).mean())
    bpy.data.images.remove(im)
    return round(v, 3)


def caisson():
    """彩画藻井：外框（群青 + 彩画带）、4×4 井口天花（中间 2×2 换成八角井和圆光）、金色支条、灯带。
    中心 (20.9, 7.25)：房间正中往东挪 0.9 m，让开西墙的小楼阁。"""
    cx, cy = 20.9, 7.25
    mb = MB()
    R_out, R_in = 1.8, 1.5
    zb, zt = 8.42, ZC
    # 外框四边（南北两根长，东西两根夹在中间，转角不重叠）
    for k in range(4):
        ang = k * 90
        rot = Matrix.Rotation(math.radians(ang), 4, "Z")
        c = Vector((cx, cy, 0)) + rot @ Vector((0, -(R_out + R_in) / 2, (zb + zt) / 2))
        mb.box(c, (2 * R_out if k % 2 == 0 else 2 * R_in, R_out - R_in, zt - zb), ang, M["群青"])
        # 外侧面、内侧面彩画
        for side, r in ((1, R_out + 0.002), (-1, R_in - 0.002)):
            L = 2 * r
            nloc = rot @ Vector((0, -side, 0))
            dloc = rot @ Vector((1, 0, 0))
            a = Vector((cx, cy, 0)) + rot @ Vector((0, -r, 0)) - dloc * (L / 2)
            f = dict(a=Vector((a.x, a.y)), d=Vector((dloc.x, dloc.y)), n=Vector((nloc.x, nloc.y)), L=L)
            frieze_quads(mb, f, 0.0, L, zb + 0.02, zt - 0.02, 0.0, 0.62)
        # 底面金边
        c2 = Vector((cx, cy, 0)) + rot @ Vector((0, -R_out + 0.015, zb - 0.012))
        mb.box(c2, (2 * R_out, 0.03, 0.024), ang, M["金"])
        c3 = Vector((cx, cy, 0)) + rot @ Vector((0, -R_in - 0.015, zb - 0.012))
        mb.box(c3, (2 * R_in, 0.03, 0.024), ang, M["金"])
        # 内侧暗藏灯带
        c4 = Vector((cx, cy, 0)) + rot @ Vector((0, -R_in + 0.03, zt - 0.03))
        mb.box(c4, (2 * R_in - 0.1, 0.03, 0.02), ang, M["灯带"])
    # 井口天花：4×4 格（0.75），支条
    cell = 2 * R_in / 4
    zp = 8.66
    u0, v0, u1, v1 = RECT["天花"]
    for i in range(4):
        for j in range(4):
            if i in (1, 2) and j in (1, 2):
                continue
            x0 = cx - R_in + i * cell
            y0 = cy - R_in + j * cell
            # 朝下的面：从下面看点序逆时针
            mb.quad([(x0, y0 + cell, zp), (x0 + cell, y0 + cell, zp), (x0 + cell, y0, zp), (x0, y0, zp)], RECT["天花"], M["彩画"])
    for i in range(5):
        x = cx - R_in + i * cell
        mb.box((x, cy, zp - 0.03), (0.05, 2 * R_in, 0.06), 0, M["金"])
        y = cy - R_in + i * cell
        mb.box((cx, y, zp - 0.03), (2 * R_in, 0.05, 0.06), 0, M["金"])
    # 中间八角井：八边形围板（朱红 + 金线）往上收，顶上圆光
    r8 = cell * 0.98
    for k in range(8):
        a0 = math.radians(22.5 + 45 * k)
        a1 = math.radians(22.5 + 45 * (k + 1))
        p0 = Vector((cx + r8 * math.cos(a0), cy + r8 * math.sin(a0)))
        p1 = Vector((cx + r8 * math.cos(a1), cy + r8 * math.sin(a1)))
        mid = (p0 + p1) / 2
        L = (p1 - p0).length
        ang = math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x))
        mb.box((mid.x, mid.y, 8.645), (L, 0.06, 0.17), ang, M["朱红"])
        mb.box((mid.x, mid.y, 8.555), (L + 0.02, 0.08, 0.02), ang, M["金"])
        # 斗栱小金块
        for t in (0.25, 0.75):
            q = p0 + (p1 - p0) * t
            q = q + (Vector((cx, cy)) - q).normalized() * 0.05
            mb.box((q.x, q.y, 8.58), (0.06, 0.06, 0.05), ang, M["金"])
    r_disc = r8 * 0.93
    n = 32
    pts = [(cx + r_disc * math.cos(2 * math.pi * k / n), cy + r_disc * math.sin(2 * math.pi * k / n), 8.735) for k in range(n)]
    f = mb.bm.faces.new([mb.bm.verts.new(Vector(p)) for p in reversed(pts)])
    f.material_index = mb.mi(M["彩画"])
    u0, v0, u1, v1 = RECT["圆光"]
    for lp in f.loops:
        x, y = lp.vert.co.x, lp.vert.co.y
        lp[mb.uv].uv = (u0 + (u1 - u0) * (0.5 + (x - cx) / (2 * r_disc) * 0.97),
                        v0 + (v1 - v0) * (0.5 + (y - cy) / (2 * r_disc) * 0.97))
    mb.obj("KID_彩画藻井", role="ceiling", room=ROOM, label_zh="彩画藻井（群青 + 金 + 朱红）", clickable=True)
    # 宫灯吊灯（手机版换成单只大宫灯，省 6000 面）
    if LOW:
        place("cn_lantern", (cx, cy, 8.40 - 1.1), 0, 1.8, name="KID_藻井宫灯", role="light", room=ROOM,
                  label_zh="宫灯吊灯", float_ok=True)
    else:
        place("cn_lantern_chandelier", (cx, cy, 7.68), 0, 1.0, name="KID_藻井宫灯", role="light",
                  room=ROOM, label_zh="宫灯吊灯", float_ok=True)
    rod = kit.cylinder(0.012, 8.73 - 8.40, (cx, cy, 8.40), mat=M["金"], name="KID_宫灯吊杆", segments=8)
    kit.tag(rod, role="hanging", room=ROOM)
    # v4c：原来 100 W 点光在宫灯里面（7.95），被灯笼四面包住出不来。挪到灯笼底下（高精宫灯底 7.68、手机版大宫灯底 7.30，
    # 两版同一盏灯放 7.22），60 W、2800 K。
    put_light("KID_藻井宫灯光", (cx, cy, 7.22), 60, 2800, 0.08, ROOM, old=(100, (cx, cy, 7.95), 2700))
    # 藻井灯带光：灯带藏在井口天花（8.66）上面，光出不来；在框里沿四边放 8 盏点光，每盏 19 W，合计 152 W，3000 K。
    # 面光网页导不出去，出图和网页同用这 8 盏。
    for k in range(4):
        rot = Matrix.Rotation(math.radians(k * 90), 4, "Z")
        for t in (-0.65, 0.65):
            p = Vector((cx, cy, 0)) + rot @ Vector((t, -1.30, 0))
            put_light("KID_藻井灯带光_%d" % (2 * k + (1 if t > 0 else 0)), (p.x, p.y, 8.58), 19, 3000, 0.05, ROOM)


# =========================================================================== 3. 小楼阁双层床
LX0, LX1, LY0, LY1 = 16.12, 18.70, 4.40, 9.40
DECK_T, DECK_B = Z0 + 2.10, Z0 + 1.98
PX_E, PX_W = 18.62, 16.20
PY = (4.48, 6.95, 9.32)


def ice_crack(w, h, seed, depth=0.02, bar=0.014, m=None):
    """冰裂纹：在 w×h 的矩形里反复随机直线切分（凸多边形），所有切线 = 窗棂。返回 [(p0, p1)]（局部 s,t）。"""
    r = random.Random(seed)
    segs = []
    cells = [[(0, 0), (w, 0), (w, h), (0, h)]]
    out = []
    while cells:
        c = cells.pop()
        xs = [p[0] for p in c]
        ys = [p[1] for p in c]
        area = 0.5 * abs(sum(c[i][0] * c[i - 1][1] - c[i - 1][0] * c[i][1] for i in range(len(c))))
        if area < (0.06 if LOW else 0.028) or max(max(xs) - min(xs), max(ys) - min(ys)) < (0.24 if LOW else 0.16):
            out.append(c)
            continue
        cx = sum(xs) / len(xs) + r.uniform(-0.08, 0.08)
        cy = sum(ys) / len(ys) + r.uniform(-0.08, 0.08)
        ang = r.uniform(0, math.pi)
        dx, dy = math.cos(ang), math.sin(ang)
        A, B, cut = [], [], []
        for i in range(len(c)):
            p, q = c[i], c[(i + 1) % len(c)]
            sp = (p[0] - cx) * dy - (p[1] - cy) * dx
            sq = (q[0] - cx) * dy - (q[1] - cy) * dx
            (A if sp >= 0 else B).append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                ip = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                A.append(ip)
                B.append(ip)
                cut.append(ip)
        if len(cut) == 2 and len(A) >= 3 and len(B) >= 3:
            segs.append((cut[0], cut[1]))
            cells += [A, B]
        else:
            out.append(c)
    return segs


def lattice_panel(name, w, h, seed, frame_m, bar_m, solid_low=0.0, depth=0.03):
    """冰裂纹隔扇一扇（原点左下，沿 +X 宽、+Z 高、厚沿 Y）：边框 + 冰裂纹棂条，下部可带裙板（朱红 + 金团花）。"""
    mb = MB()
    fw = 0.045
    mb.box((w / 2, 0, fw / 2), (w, depth, fw), 0, frame_m)
    mb.box((w / 2, 0, h - fw / 2), (w, depth, fw), 0, frame_m)
    mb.box((fw / 2, 0, h / 2), (fw, depth, h), 0, frame_m)
    mb.box((w - fw / 2, 0, h / 2), (fw, depth, h), 0, frame_m)
    z_l = fw
    if solid_low > 0:
        mb.box((w / 2, 0, solid_low), (w, depth, fw), 0, frame_m)
        mb.box((w / 2, 0, (fw + solid_low) / 2), (w - 2 * fw, depth * 0.5, solid_low - fw), 0, frame_m)
        for sg in (1, -1):
            mb.cyl((w / 2, sg * (depth * 0.25 + 0.004), (fw + solid_low) / 2), min(w, solid_low) * 0.28, 0.008, M["金"], 20,
                   rot=Matrix.Rotation(math.radians(90 * sg), 4, "X"))
        z_l = solid_low + fw / 2
    iw, ih = w - 2 * fw, h - fw - z_l
    for (p, q) in ice_crack(iw, ih, seed):
        mb.seg((fw + p[0], 0, z_l + p[1]), (fw + q[0], 0, z_l + q[1]), 0.014, depth * 0.6, bar_m, up=(0, 1, 0))
    o = mb.obj(name)
    return o


def huiwen_rail(mb, p0, p1, z0, top, slat=0.09, fret=True):
    """回纹栏杆一段（p0→p1 水平）：地栿、寻杖扶手、竖棂（净缝 ≤0.065）、中段金色回纹带。"""
    p0, p1 = V2(p0), V2(p1)
    d = (p1 - p0)
    L = d.length
    d.normalize()
    n = Vector((-d.y, d.x))
    ang = math.degrees(math.atan2(d.y, d.x))
    mid = (p0 + p1) / 2
    if LOW:
        slat = 0.3           # 手机版只看样子，竖棂放稀
    mb.box((mid.x, mid.y, z0 + 0.03), (L, 0.06, 0.06), ang, M["朱红"])
    mb.box((mid.x, mid.y, top - 0.03), (L + 0.04, 0.07, 0.06), ang, M["朱红"])
    mb.box((mid.x, mid.y, top - 0.065), (L, 0.05, 0.012), ang, M["金"])
    k = max(1, int(round(L / slat)))
    for i in range(k + 1):
        s = min(L - 0.01, max(0.01, L * i / k))
        p = p0 + d * s
        mb.box((p.x, p.y, (z0 + 0.06 + top - 0.06) / 2), (0.02, 0.03, top - 0.12 - z0), ang, M["朱红"])
    # 回纹带（金，贴在两面）
    if not fret or LOW:
        return
    zb, zt = z0 + 0.33, z0 + 0.45
    u = 0.17
    nn = int(L / u)
    s0 = (L - nn * u) / 2
    for side in (1, -1):
        off = n * (0.021 * side)
        for i in range(nn):
            s = s0 + i * u
            pts = [(s + 0.0, zt), (s + 0.13, zt), (s + 0.13, zb + 0.03), (s + 0.04, zb + 0.03), (s + 0.04, zt - 0.045),
                   (s + 0.09, zt - 0.045)]
            for (sa, za), (sb, zb2) in zip(pts[:-1], pts[1:]):
                q0 = p0 + d * sa + off
                q1 = p0 + d * sb + off
                mb.seg((q0.x, q0.y, za), (q1.x, q1.y, zb2), 0.012, 0.008, M["金"], up=(n.x, n.y, 0))
        q0 = p0 + d * s0 + off
        q1 = p0 + d * (L - s0) + off
        mb.seg((q0.x, q0.y, zb), (q1.x, q1.y, zb), 0.012, 0.008, M["金"], up=(n.x, n.y, 0))


def loft_bed():
    """小楼阁双层床：下层书房（书桌、椅、书架、台灯），上层卧榻（床垫、被、枕，护栏高出床垫 0.53、缝 ≤0.065）；
    朱红柱、群青金彩画横楣、回纹栏杆、冰裂纹挂落和隔扇；东侧带扶手的抽屉台阶。"""
    mb = MB()
    # 柱：东三根、西两根（贴西墙）
    posts = [(PX_E, y) for y in PY] + [(PX_W, PY[0]), (PX_W, PY[2])]
    for x, y in posts:
        if x == PX_E and y == PY[0]:          # v6：东南角楼板以下那截往北收，转角让出路；上面照旧，斜撑托住楼板角
            yl = y + 0.22
            mb.cyl((x, yl, Z0), 0.1, 0.07, M["汉白玉"], 16, r2=0.09)
            mb.cyl((x, yl, Z0 + 0.07), 0.075, DECK_B - Z0 - 0.07, M["朱红"], 36)
            mb.cyl((x, y, DECK_T), 0.075, 8.36 - DECK_T, M["朱红"], 36)
            mb.seg((x, yl, DECK_B - 0.3), (x, y - 0.03, DECK_B - 0.02), 0.06, 0.06, M["朱红"], up=(1, 0, 0))
        else:
            mb.cyl((x, y, Z0), 0.1, 0.07, M["汉白玉"], 16, r2=0.09)
            mb.cyl((x, y, Z0 + 0.07), 0.075, 8.36 - Z0 - 0.07, M["朱红"], 36)
        mb.cyl((x, y, DECK_T + 0.78), 0.082, 0.03, M["金"], 20)
        mb.cyl((x, y, 8.30), 0.082, 0.06, M["金"], 20)
    # 平台（深色木）+ 檐口彩画
    deck = kit.beveled_box((LX1 - LX0, LY1 - LY0, DECK_T - DECK_B), ((LX0 + LX1) / 2, (LY0 + LY1) / 2, DECK_B),
                           mat=M["木"], name="KID_楼阁_平台", anchor="bottom", width=0.006)
    kit.tag(deck, room=ROOM, collide=True, label_zh="小楼阁平台（+2.1）")
    fe = dict(a=Vector((LX1 + 0.001, LY0)), d=Vector((0, 1)), n=Vector((1, 0)), L=LY1 - LY0)
    frieze_quads(mb, fe, 0, fe["L"], DECK_B + 0.005, DECK_T - 0.005, 0.0, 0.24)
    for (a, d, n, L) in ((Vector((LX0, LY0 - 0.001)), Vector((1, 0)), Vector((0, -1)), LX1 - LX0),
                         (Vector((LX0, LY1 + 0.001)), Vector((1, 0)), Vector((0, 1)), LX1 - LX0)):
        frieze_quads(mb, dict(a=a, d=d, n=n, L=L), 0, L, DECK_B + 0.005, DECK_T - 0.005, 0.0, 0.24)
    # 横楣（群青，外面彩画）：东、南、北
    zb, zt = 8.36, 8.58
    mb.box((PX_E, (LY0 + LY1) / 2, (zb + zt) / 2), (0.12, LY1 - LY0, zt - zb), 0, M["群青"])
    mb.box(((LX0 + LX1) / 2, PY[0], (zb + zt) / 2), (LX1 - LX0, 0.12, zt - zb), 0, M["群青"])
    mb.box(((LX0 + LX1) / 2, PY[2], (zb + zt) / 2), (LX1 - LX0, 0.12, zt - zb), 0, M["群青"])
    frieze_quads(mb, dict(a=Vector((PX_E + 0.061, LY0)), d=Vector((0, 1)), n=Vector((1, 0)), L=LY1 - LY0), 0, LY1 - LY0,
                 zb + 0.01, zt - 0.01, 0.0, 0.44)
    frieze_quads(mb, dict(a=Vector((LX0, PY[0] - 0.061)), d=Vector((1, 0)), n=Vector((0, -1)), L=LX1 - LX0), 0,
                 LX1 - LX0, zb + 0.01, zt - 0.01, 0.0, 0.44)
    frieze_quads(mb, dict(a=Vector((LX0, PY[2] + 0.061)), d=Vector((1, 0)), n=Vector((0, 1)), L=LX1 - LX0), 0,
                 LX1 - LX0, zb + 0.01, zt - 0.01, 0.0, 0.44)
    for zz in (zb - 0.012, zt + 0.012):
        mb.box((PX_E, (LY0 + LY1) / 2, zz), (0.13, LY1 - LY0, 0.024), 0, M["金"])
    # 金雀替（东柱两侧）
    for y in PY:
        for s in (-1, 1):
            if (y == PY[0] and s < 0) or (y == PY[2] and s > 0):
                continue
            pts = [(0, 0), (0.42, 0), (0.06, -0.24), (0, -0.24)]
            for i in range(3):
                q0 = pts[i]
                q1 = pts[i + 1]
                mb.seg((PX_E, y + s * (0.075 + q0[0]), zb + q0[1]), (PX_E, y + s * (0.075 + q1[0]), zb + q1[1]),
                       0.035, 0.05, M["金"], up=(1, 0, 0))
            mb.box((PX_E, y + s * 0.2, zb - 0.06), (0.04, 0.24, 0.11), 0, M["金"])
    # 栏杆（东段让出台阶口 y 6.35~6.95）
    top = DECK_T + 0.75
    huiwen_rail(mb, (PX_E, PY[0] + 0.08), (PX_E, 5.97), DECK_T, top)
    huiwen_rail(mb, (PX_E, PY[1] + 0.08), (PX_E, PY[2] - 0.08), DECK_T, top)
    huiwen_rail(mb, (PX_W + 0.0, PY[0]), (PX_E - 0.08, PY[0]), DECK_T, top)
    huiwen_rail(mb, (PX_W + 0.0, PY[2]), (PX_E - 0.08, PY[2]), DECK_T, top)
    KID_v5.marble_rail(mb, (18.68, 6.9465), (19.629, 6.9465), Z0 + 1.89, top)   # v6b：台阶顶朝门那端的短栏
    mb.cyl((PX_E, 5.97, DECK_T), 0.04, 0.8, M["朱红"], 36)
    mb.sphere((PX_E, 5.97, DECK_T + 0.82), 0.045, M["金"], 12, 8)
    # 挂落（冰裂纹，东面书房口上方）
    mb.obj("KID_小楼阁", room=ROOM, label_zh="小楼阁双层床（下学习上睡觉）", clickable=True, collide=True)
    KID_v5.canopy()      # v5：黄琉璃小檐、斗拱、床顶藻井
    hl = lattice_panel("KID_楼阁_挂落_冰裂纹", PY[2] - PY[1] - 0.15, 0.24, 11, M["朱红"], M["金"], depth=0.025)
    hl.location = (PX_E, PY[1] + 0.075, DECK_B - 0.24)
    hl.rotation_euler = (0, 0, math.radians(90))
    kit.tag(hl, room=ROOM, role="trim", label_zh="冰裂纹挂落")
    # 北面冰裂纹隔扇 4 扇（书房北侧）
    w4 = (PX_E - 0.075 - (PX_W + 0.075)) / 4
    proto = lattice_panel("KID_冰裂纹隔扇", w4 - 0.006, DECK_B - Z0 - 0.02, 7, M["朱红"], M["金"], solid_low=0.62)
    for i in range(4):
        o = proto if i == 0 else kit.dup(proto, name="KID_冰裂纹隔扇_%d" % i)
        o.location = (PX_W + 0.0 + i * 0.045, PY[2] - 0.08, Z0 + 0.01)      # 折开收在西北角
        o.rotation_euler = (0, 0, math.radians(-90))
        kit.tag(o, room=ROOM, role="trim", label_zh="冰裂纹隔扇", collide=True)
    stair_drawers()
    study()
    upper_bed()
    # v6：楼阁两角改成贴柱子的硬壁灯（在栏外，没有绳和穗子），离床帐 ≥0.30
    for (x, y, py) in ((18.95, 4.48, PY[0]), (19.02, 9.60, PY[2])):      # 北边那盏往东北挪，离床帐 ≥0.30
        arm = MB()
        arm.box((PX_E + 0.082, py, 7.86), (0.016, 0.12, 0.2), 0, M["金"])
        arm.seg((PX_E + 0.08, py, 7.87), (x, y, 7.87), 0.026, 0.026, M["金"])
        arm.seg((PX_E + 0.08, py, 7.74), (x - 0.06, y, 7.86), 0.018, 0.018, M["金"])
        arm.obj("KID_宫灯挂钩_%d" % int(py), role="trim", room=ROOM)
        lb = MB()
        palace_lamp(lb, x, y, 7.88, 0.8)
        lb.obj("KID_宫灯_%d" % int(py), role="light", room=ROOM, label_zh="宫灯", float_ok=True, asset="cn_lantern")
        put_light("KID_宫灯光_%d" % int(py), (x, y, 7.82), 30, 2700, 0.04, ROOM, old=(18, (x, y, 7.80), 2400))


def stair_drawers():
    """带扶手的抽屉台阶：9 级（踏高 0.21、踏宽 0.25），踢面是抽屉；东面 16 cm 做成一格一格的抽屉和玩具格
    （铜拉环贴着面，凸出 ≤12 mm）；北头是一扇山水画屏。"""
    x0, x1 = 18.76, 19.66                      # v6：加宽 0.2，扶手里侧 x ≥19.56
    xs = x1 - 0.16
    y0 = 4.62                                  # v6：第一级往北收，台阶脚前 ≥0.90
    ye = y0 + 9 * 0.25
    mb = MB()
    for i in range(1, 10):
        ya = y0 + (i - 1) * 0.25
        za, zb = Z0 + (i - 1) * 0.21, Z0 + i * 0.21
        mb.box(((x0 + xs) / 2, (ya + ye) / 2, (za + zb) / 2), (xs - x0, ye - ya, zb - za), 0, M["木"])
        mb.box(((xs + x1) / 2, ya + 0.125, zb - 0.015), (x1 - xs, 0.25, 0.03), 0, M["木"])          # 踏面盖到东沿
        mb.box(((x0 + x1) / 2, ya + 0.01, zb - 0.01), (x1 - x0 + 0.01, 0.03, 0.02), 0, M["朱红"])       # 踏口
        mb.box(((x0 + x1) / 2, ya - 0.006, (za + zb) / 2 - 0.005), (x1 - x0 - 0.06, 0.012, zb - za - 0.045), 0, M["木"])
        mb.box(((x0 + x1) / 2, ya - 0.016, (za + zb) / 2), (0.16, 0.012, 0.022), 0, M["铜"])
    # 东面：四列，从南往北一列比一列高一格
    rowh, t = 0.42, 0.022
    mb.box((xs + 0.006, (y0 + 0.25 + ye) / 2, Z0 + 0.21), (0.012, 2.0, 0.42), 0, M["墙"])
    for ci, ya in enumerate((y0 + 0.25, y0 + 0.75, y0 + 1.25, y0 + 1.75)):
        yb = ya + 0.5
        n = ci + 1
        if n > 1:
            mb.box((xs + 0.006, (ya + yb) / 2, Z0 + rowh * (n + 1) / 2), (0.012, 0.5, rowh * (n - 1)), 0, M["墙"])
        for y_ in (ya + t / 2, yb - t / 2):
            mb.box(((xs + x1) / 2, y_, Z0 + n * rowh / 2), (x1 - xs, t, n * rowh), 0, M["木"])
        for k in range(n + 1):
            zz = Z0 + min(n * rowh - t / 2, max(t / 2, k * rowh))
            mb.box(((xs + x1) / 2, (ya + yb) / 2, zz), (x1 - xs, 0.5, t), 0, M["木"])
        # 上面那半级三角补平
        mb.box(((xs + x1) / 2, ya + 0.375, Z0 + n * rowh + 0.09), (x1 - xs, 0.25, 0.18), 0, M["木"])
        for k in range(n):
            zc_ = Z0 + k * rowh + rowh / 2
            yc_ = (ya + yb) / 2
            if (ci, k) in ((1, 0), (2, 1), (3, 2)):                                                      # 敞开的玩具格
                zf = Z0 + k * rowh + t
                if ci == 1:                                                                              # 摞积木
                    for j, (c, dy, dz) in enumerate((("笔红", -0.09, 0), ("笔蓝", 0.02, 0), ("笔黄", -0.035, 0.09))):
                        mb.box((x1 - 0.08, yc_ + dy, zf + 0.044 + dz), (0.088, 0.088, 0.088), 8 - j * 9, M[c])
                elif ci == 2:                                                                            # 小鼓和皮球
                    mb.cyl((x1 - 0.085, yc_ - 0.09, zf), 0.07, 0.11, M["朱红"], 12)
                    for dz in (0.012, 0.098):
                        mb.cyl((x1 - 0.085, yc_ - 0.09, zf + dz), 0.074, 0.012, M["金"], 12)
                    mb.sphere((x1 - 0.085, yc_ + 0.1, zf + 0.07), 0.07, M["群青"], 12, 8)
                else:                                                                                    # 小木马
                    mb.box((x1 - 0.085, yc_, zf + 0.012), (0.05, 0.2, 0.024), 0, M["朱红"])
                    for dy in (-0.06, 0.06):
                        mb.box((x1 - 0.085, yc_ + dy, zf + 0.06), (0.026, 0.022, 0.075), 0, M["笔黄"])
                    mb.box((x1 - 0.085, yc_, zf + 0.125), (0.06, 0.17, 0.06), 0, M["笔黄"])
                    mb.box((x1 - 0.085, yc_ + 0.095, zf + 0.19), (0.045, 0.05, 0.11), 0, M["笔黄"])
                continue
            mb.box((x1 - 0.014, yc_, zc_), (0.016, 0.5 - 2 * t - 0.012, rowh - t - 0.014), 0, M["木"])       # 抽屉面
            mb.box((x1 - 0.005, yc_, zc_), (0.004, 0.32, rowh - 0.14), 0, M["花梨浅"])
            mb.box((x1 - 0.002, yc_, zc_ + 0.03), (0.004, 0.05, 0.05), 0, M["铜"])                        # 铜面叶
            if LOW:
                mb.box((x1 + 0.002, yc_, zc_ - 0.012), (0.006, 0.07, 0.014), 0, M["铜"])
            else:
                ring = [(x1 + 0.004, yc_ + 0.03 * math.sin(2 * math.pi * j / 12), zc_ - 0.004 - 0.03 * math.cos(2 * math.pi * j / 12) + 0.008)
                        for j in range(13)]
                KID_v5.tube(mb, ring, 0.0045, M["铜"], 5)
    mb.box((x1 - 0.005, y0 + 0.125, Z0 + 0.105), (0.01, 0.25, 0.21), 0, M["木"])
    mb.box((x1 + 0.006, (y0 + ye) / 2, Z0 + 0.03), (0.012, ye - y0, 0.06), 0, M["朱红"])          # 踢脚
    # 北头：花梨背板，正面是白石西洋楼石龛（一进门就撞见）
    top = Z0 + 1.89
    mb.box(((x0 + x1) / 2, ye + 0.018, (Z0 + top) / 2), (x1 - x0, 0.036, top - Z0), 0, M["木"])
    # v6 靠床那边的栏板：第 3–9 级，从踏面到床板底整块封死（平板，没有能踩的横条）
    for i in range(3, 11):
        ya, yb = (y0 + (i - 1) * 0.25, y0 + i * 0.25) if i <= 9 else (ye, 6.875)
        za = Z0 + (min(i, 10) - 1) * 0.21 - (0.21 if i == 10 else 0.0)
        mb.box((18.736, (ya + yb) / 2, (za + DECK_B) / 2), (0.042, yb - ya, DECK_B - za), 0, M["木"])
        mb.box((18.758, ya + 0.006, (za + 0.21 + DECK_B) / 2), (0.003, 0.012, max(0.02, DECK_B - za - 0.21)), 0, M["金"])
    o = mb.obj("KID_抽屉台阶", room=ROOM, label_zh="抽屉台阶（一格一格的抽屉和玩具格，上楼阁）", clickable=True, collide=True)
    KID_v5.stair_niche(x0, x1, ye + 0.036)
    # 扶手：东侧
    hb = MB()
    xr = x1 - 0.048                            # v6：台阶净宽 ≥0.80
    p_bot = Vector((xr, y0 + 0.08, Z0 + 0.21 + 1.10 + 0.84 * 0.08))          # 扶手顶离每一级踏面 ≥1.10
    p_top = Vector((xr, ye - 0.05, Z0 + 0.21 + 1.10 + 0.84 * (ye - 0.05 - y0)))
    hb.cyl((xr, y0 + 0.08, Z0 + 0.21), 0.035, p_bot.z - Z0 - 0.21 + 0.02, M["朱红"], 12)
    hb.sphere((xr, y0 + 0.08, p_bot.z + 0.05), 0.045, M["金"], 12, 8)
    hb.cyl((xr, ye - 0.05, Z0 + 1.89), 0.035, p_top.z - Z0 - 1.89 + 0.02, M["朱红"], 12)
    hb.sphere((xr, ye - 0.05, p_top.z + 0.05), 0.045, M["金"], 12, 8)
    hb.seg(p_bot, p_top, 0.05, 0.05, M["朱红"], up=(1, 0, 0))
    yy = y0 + 0.18
    while yy < ye - 0.11:
        k = min(9, int((yy - y0) / 0.25) + 1)
        zt = Z0 + k * 0.21
        t = (yy - p_bot.y) / (p_top.y - p_bot.y)
        zr = p_bot.z + (p_top.z - p_bot.z) * t - 0.03
        hb.box((xr, yy, (zt + zr) / 2), (0.018, 0.018, zr - zt), 0, M["朱红"])
        yy += 0.095
    hb.obj("KID_台阶扶手", room=ROOM, label_zh="台阶扶手", collide=True, float_ok=True)   # 立在踏步上，踏步下面是抽屉空格


def books(mb, x0, y0, z0, length, along, depth_dir, max_h=0.3, seed=0, rotz=0):
    """一排书：along/depth_dir 为二维单位向量。"""
    r = random.Random(seed)
    cols = [M["群青"], M["朱红"], M["枣红"], M["汉白玉"], M["石青"], M["垫"]]
    s = 0.0
    a = V2(along)
    dd = V2(depth_dir)
    ang = math.degrees(math.atan2(a.y, a.x))
    while s < length - 0.03:
        t = r.uniform(0.018, 0.045) * (5.0 if LOW else 1.0)
        h = r.uniform(0.6, 1.0) * max_h
        dep = r.uniform(0.15, 0.21)
        c = Vector((x0, y0)) + a * (s + t / 2) + dd * (dep / 2)
        mb.box((c.x, c.y, z0 + h / 2), (t - 0.002, dep, h), ang, r.choice(cols))
        s += t
        if r.random() < 0.08:
            s += 0.05


def study():
    """下层书房：中式书案、官帽椅、书架（背靠台阶）、宫灯台灯、墙上书搁板、吸顶灯。"""
    mb = MB()
    # 书案（沿西墙）
    dx0, dx1, dy0, dy1, h = 16.16, 16.76, 7.05, 8.75, Z0 + 0.68
    mb.box(((dx0 + dx1) / 2, (dy0 + dy1) / 2, h - 0.02), (dx1 - dx0, dy1 - dy0, 0.04), 0, M["木"])
    mb.box(((dx0 + dx1) / 2, (dy0 + dy1) / 2, h - 0.06), (dx1 - dx0 - 0.06, dy1 - dy0 - 0.06, 0.04), 0, M["朱红"])
    for x in (dx0 + 0.04, dx1 - 0.04):
        for y in (dy0 + 0.04, dy1 - 0.04):
            mb.box((x, y, (Z0 + h - 0.04) / 2), (0.05, 0.05, h - 0.04 - Z0), 0, M["朱红"])
    books(mb, 16.2, 8.25, h, 0.42, (0, 1), (1, 0), 0.26, 3)
    # 书架（背靠台阶，面朝西）
    bx0, bx1, by0, by1 = 18.30, 18.58, 4.58, 6.86
    top = DECK_B - 0.02
    mb.box((bx1 - 0.01, (by0 + by1) / 2, (Z0 + top) / 2), (0.02, by1 - by0, top - Z0), 0, M["枣红"])
    for y in (by0 + 0.015, by1 - 0.015, (by0 + by1) / 2):
        mb.box(((bx0 + bx1) / 2, y, (Z0 + top) / 2), (bx1 - bx0, 0.03, top - Z0), 0, M["木"])
    zz = Z0 + 0.06
    k = 0
    while zz < top - 0.2:
        mb.box(((bx0 + bx1) / 2, (by0 + by1) / 2, zz), (bx1 - bx0, by1 - by0, 0.025), 0, M["木"])
        for (ya, yb) in ((by0 + 0.03, (by0 + by1) / 2 - 0.015), ((by0 + by1) / 2 + 0.015, by1 - 0.03)):
            books(mb, bx1 - 0.03, ya, zz + 0.0125, yb - ya, (0, 1), (-1, 0), 0.3, seed=k)
            k += 1
        zz += 0.36
    # 书架和台阶之间的缝：两头各一块朱红挡板
    for y in (4.56, 6.86):
        mb.box((18.6625, y, (Z0 + DECK_B) / 2), (0.185, 0.03, DECK_B - Z0), 0, M["朱红"])
    # 墙上书搁板（西墙，书案上方）
    mb.box((16.25, 7.9, 6.25), (0.24, 1.3, 0.03), 0, M["木"])
    for y in (7.3, 8.5):
        mb.box((16.2, y, 6.17), (0.14, 0.03, 0.14), 0, M["金"])
    books(mb, 16.14, 7.3, 6.265, 1.2, (0, 1), (1, 0), 0.24, 9)
    # 南端玩具矮柜
    mb.box((16.9, 4.78, Z0 + 0.36), (1.3, 0.4, 0.72), 0, M["朱红"])
    for i in range(3):
        mb.box((16.47 + i * 0.43, 4.575, Z0 + 0.36), (0.39, 0.01, 0.6), 0, M["枣红"])
        mb.box((16.47 + i * 0.43, 4.565, Z0 + 0.5), (0.08, 0.012, 0.015), 0, M["铜"])
    mb.box((16.9, 4.78, Z0 + 0.73), (1.34, 0.44, 0.025), 0, M["木"])
    # 吸顶灯（平台底）
    mb.cyl((17.4, 7.9, DECK_B - 0.03), 0.16, 0.03, M["灯罩暖"], 24)
    mb.cyl((17.4, 7.9, DECK_B - 0.008), 0.18, 0.008, M["金"], 24)
    mb.obj("KID_下层书房", room=ROOM, label_zh="下层书房", clickable=True, collide=True)
    kit.light("point", (17.4, 7.9, DECK_B - 0.12), 25, 3000, size=0.1, name="KID_书房吸顶光", room=ROOM)
    ch = place("cn_armchair", (17.18, 7.85, Z0), -90, 0.88, name="KID_书房_官帽椅", room=ROOM,
                   label_zh="书桌椅", clickable=True, collide=True)
    # 宫灯台灯
    lamp = MB()
    lx, ly, lz = 16.32, 8.55, Z0 + 0.68
    lamp.cyl((lx, ly, lz), 0.07, 0.02, M["木"], 16)
    lamp.cyl((lx, ly, lz + 0.02), 0.012, 0.18, M["金"], 8)
    for k in range(6):
        a0 = math.radians(60 * k)
        a1 = math.radians(60 * (k + 1))
        r = 0.1
        p0 = (lx + r * math.cos(a0), ly + r * math.sin(a0))
        p1 = (lx + r * math.cos(a1), ly + r * math.sin(a1))
        lamp.poly([(p0[0], p0[1], lz + 0.2), (p1[0], p1[1], lz + 0.2), (p1[0], p1[1], lz + 0.44), (p0[0], p0[1], lz + 0.44)],
                  M["灯罩红"])
        lamp.seg((p0[0], p0[1], lz + 0.19), (p0[0], p0[1], lz + 0.45), 0.012, 0.012, M["朱红"])
    lamp.cyl((lx, ly, lz + 0.44), 0.115, 0.02, M["朱红"], 6)
    lamp.cyl((lx, ly, lz + 0.19), 0.115, 0.015, M["朱红"], 6)
    lamp.sphere((lx, ly, lz + 0.48), 0.025, M["金"], 10, 6)
    lamp.obj("KID_宫灯台灯", room=ROOM, label_zh="台灯", clickable=True)
    # v4c：灯罩上下都是实心朱红盖，原来 8 W 关在里面；挪到下盖底下 2.5 cm、偏开灯杆 0.05，照书桌，20 W、2700 K
    put_light("KID_台灯光", (lx + 0.05, ly, lz + 0.165), 20, 2700, 0.03, ROOM, old=(8, (lx, ly, lz + 0.32), 2600))


def upper_bed():
    """上层卧榻（第二版做足）：2.0×2.0 大床垫，群青缎面锦被（面上金色祥云、朱红回纹边，图集云纹），
    朱红缎枕金边、金色圆枕，被子上两只小玩偶（小熊、小猪），西北角朱漆床头柜 + 宫灯小台灯，
    东边挂金纱幔（两侧束起、顶上一道帐檐）；南半边香槟金软垫游戏区、炕桌、蒲团。护栏照旧（高出床垫 0.53、缝 0.07）。"""
    z = DECK_T
    mb = MB()
    bx0, bx1, by0, by1 = 16.52, 18.52, 7.25, 9.25
    bcx, bcy = (bx0 + bx1) / 2, (by0 + by1) / 2
    o = kit.beveled_box((bx1 - bx0, by1 - by0, 0.22), (bcx, bcy, z), mat=M["床垫"], name="KID_床垫", anchor="bottom",
                        width=0.04, segments=3)
    kit.tag(o, room=ROOM, label_zh="上层大床（睡觉，2.0×2.0）", clickable=True, collide=True)
    zq = z + 0.215
    KID_v5.quilt()      # v5：有褶的锦缎被
    KID_v5.fold_soft()      # v6：软的白布翻边，替掉那条硬板
    for x in (17.02, 18.02):
        KID_v5.pillow(x, 9.02, zq)      # v5：软枕，有脑袋窝
    bol = kit.cylinder(0.075, 1.8, (16.62, 9.21, zq + 0.075), (0, 90, 0), mat=M["垫"], name="KID_圆枕", segments=sg(16))
    kit.tag(bol, room=ROOM)
    # 被子上的小玩偶
    for key, x, y, h, r in (("熊", 17.95, 8.15, 0.3, -150), ("猪", 17.0, 8.35, 0.17, 160)):
        t = make_plush(key, h=h, name="KID_床上小玩偶_" + key, target=1200)
        drop(t, x, y, r, 0.02, floor_z=z, z_from=z + 0.9)        # 从床面以上往下打，落在被子上
        kit.tag(t, room=ROOM, label_zh="小玩偶", float_ok=True)
    # 床头柜 + 宫灯小台灯（西北角，原来的床头壁灯撤掉）
    nx, ny = 16.33, 8.18                       # v6：离北栏 ≥0.9，站上去翻不出
    mb.box((nx, ny, z + 0.17), (0.3, 0.36, 0.34), 0, M["朱红"])
    mb.box((nx, ny, z + 0.345), (0.32, 0.38, 0.02), 0, M["木"])
    mb.box((nx + 0.152, ny, z + 0.2), (0.006, 0.28, 0.1), 0, M["枣红"])
    mb.box((nx + 0.158, ny, z + 0.2), (0.008, 0.06, 0.012), 0, M["铜"])
    bl = MB()
    palace_lamp(bl, nx, ny, z + 0.355, 0.75)
    bl.obj("KID_床头宫灯", room=ROOM, label_zh="床头小宫灯", clickable=True)
    # v4c：同台灯，挪到灯罩下盖底下、偏开灯杆，床头阅读灯 10 W、2700 K
    put_light("KID_床头灯光", (nx + 0.04, ny, z + 0.355 + 0.12), 10, 2700, 0.03, ROOM, old=(6, (nx, ny, z + 0.355 + 0.24), 2600))
    # 金纱幔：东边两片（束起）+ 顶上帐檐
    gauze(18.56, 7.55, 0.6, 8.34, z + 0.02, z + 0.75, "KID_纱幔_南")
    gauze(18.56, 8.95, 0.6, 8.34, z + 0.02, z + 0.75, "KID_纱幔_北")
    valance(18.565, by0 - 0.1, by1 + 0.05, 8.34, 8.14, "KID_纱幔_帐檐")
    # 游戏区软垫
    pad = kit.beveled_box((2.36, 2.55, 0.05), (17.34, 5.92, z), mat=M["垫"], name="KID_楼阁软垫", anchor="bottom",
                          width=0.02, segments=2)
    kit.tag(pad, room=ROOM, collide=True)
    for (x, y) in ((16.7, 5.3), (17.9, 5.0)):
        c = kit.lathe([(0, 0), (0.2, 0), (0.24, 0.04), (0.23, 0.1), (0.18, 0.13), (0, 0.135)], 36, (x, y, z + 0.05),
                      mat=M["枕"], name="KID_蒲团")
        kit.tag(c, room=ROOM)
    # 炕桌 + 宫灯
    mb.box((17.3, 5.75, z + 0.05 + 0.27), (0.7, 0.45, 0.03), 0, M["朱红"])
    for dx in (-0.31, 0.31):
        for dy in (-0.19, 0.19):
            mb.box((17.3 + dx, 5.75 + dy, z + 0.05 + 0.13), (0.04, 0.04, 0.26), 0, M["朱红"])
    mb.box((17.3, 5.75, z + 0.05 + 0.24), (0.66, 0.41, 0.03), 0, M["枣红"])
    books(mb, 17.05, 5.62, z + 0.05 + 0.285, 0.2, (1, 0), (0, 1), 0.05, 21)
    mb.obj("KID_楼阁上层家具", room=ROOM)
    kl = MB()
    palace_lamp(kl, 17.48, 5.82, z + 0.05 + 0.285, 0.6)
    kl.obj("KID_炕桌小宫灯", role="light", room=ROOM, label_zh="小宫灯", asset="cn_lantern")


def palace_lamp(mb, lx, ly, lz, s=1.0):
    """六角宫灯小台灯（木座、金杆、红绸灯罩、朱红框、金顶珠）。"""
    mb.cyl((lx, ly, lz), 0.07 * s, 0.02 * s, M["木"], 16)
    mb.cyl((lx, ly, lz + 0.02 * s), 0.012 * s, 0.18 * s, M["金"], 8)
    for k in range(6):
        a0 = math.radians(60 * k)
        a1 = math.radians(60 * (k + 1))
        r = 0.1 * s
        p0 = (lx + r * math.cos(a0), ly + r * math.sin(a0))
        p1 = (lx + r * math.cos(a1), ly + r * math.sin(a1))
        mb.poly([(p0[0], p0[1], lz + 0.2 * s), (p1[0], p1[1], lz + 0.2 * s), (p1[0], p1[1], lz + 0.44 * s),
                 (p0[0], p0[1], lz + 0.44 * s)], M["灯罩红"])
        mb.seg((p0[0], p0[1], lz + 0.19 * s), (p0[0], p0[1], lz + 0.45 * s), 0.012 * s, 0.012 * s, M["朱红"])
    mb.cyl((lx, ly, lz + 0.44 * s), 0.115 * s, 0.02 * s, M["朱红"], 6)
    mb.cyl((lx, ly, lz + 0.19 * s), 0.115 * s, 0.015 * s, M["朱红"], 6)
    mb.sphere((lx, ly, lz + 0.48 * s), 0.025 * s, M["金"], 10, 6)


def gauze(x, yc, w, ztop, zbot, ztie, name):
    """一片纱幔（在 x 平面里沿 y 展开）：上宽下散、中间束起，褶子用正弦起伏。双面半透明金纱。"""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    nc, nr = (8, 6) if LOW else (16, 10)
    grid = []
    for j in range(nr + 1):
        t = j / nr
        zz = ztop + (zbot - ztop) * t
        # 束起处收窄到 0.18，往下又散开到 0.55
        if zz >= ztie:
            k = (ztop - zz) / max(1e-3, ztop - ztie)
            half = w / 2 * (1 - 0.82 * k)
        else:
            k = (ztie - zz) / max(1e-3, ztie - zbot)
            half = w / 2 * (0.18 + 0.37 * k)
        row = []
        for i in range(nc + 1):
            s = -1 + 2 * i / nc
            amp = 0.02 * (half / (w / 2) + 0.3)
            row.append(bm.verts.new((x + amp * math.sin(i * math.pi * 0.9), yc + s * half, zz)))
        grid.append(row)
    for j in range(nr):
        for i in range(nc):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co.y, lp.vert.co.z)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["纱"])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    COLL.objects.link(o)
    kit.tag(o, room=ROOM, role="hanging", label_zh="金纱幔")
    tie = kit.cylinder(0.05, 0.06, (x, yc, ztie - 0.03), mat=M["金"], name=name + "_束带", segments=sg(12))
    kit.tag(tie, room=ROOM, role="hanging")


def valance(x, y0, y1, ztop, zbot, name):
    """帐檐：沿 y 的一道短纱，下沿波浪。"""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    n = 16 if LOW else 40
    top, bot = [], []
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        sag = 0.06 * abs(math.sin(i / n * math.pi * 4))
        top.append(bm.verts.new((x, y, ztop)))
        bot.append(bm.verts.new((x + 0.02 * math.sin(i * 1.3), y, zbot - sag)))
    for i in range(n):
        f = bm.faces.new((top[i], top[i + 1], bot[i + 1], bot[i]))
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.y, lp.vert.co.z)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["纱"])
    o = bpy.data.objects.new(name, me)
    COLL.objects.link(o)
    kit.tag(o, room=ROOM, role="hanging", label_zh="纱幔帐檐")
    rod = kit.cylinder(0.012, y1 - y0, (x, y0, ztop + 0.01), (-90, 0, 0), mat=M["金"], name=name + "_杆", segments=sg(8))
    kit.tag(rod, room=ROOM, role="hanging")


# =========================================================================== 4. 十二生肖毛绒玩偶沙发
PAL = {
    "虎": ("#E0822E", "#FFD9A8"), "龙": ("#E2B23A", "#FFF0B8"), "马": ("#8B5A3A", "#E6C3A0"),
    "猴": ("#6E4A33", "#D9B48F"), "狗": ("#D7A86C", "#FFE6C2"), "牛": ("#9C6B44", "#E7C9A6"),
    "猪": ("#F0B2B6", "#FFE2E4"), "鼠": ("#A9A4A0", "#F0ECE8"), "鸡": ("#F2CC52", "#FFF3C0"),
    "蛇": ("#79A7DA", "#DDEBFF"), "白": ("#F4EEE4", "#FFFFFF"), "红": ("#C9372C", "#FFB0A0"),
    "深": ("#3A2619", "#7A5A40"), "粉": ("#E58C98", "#FFD0D8"), "米": ("#E9D2A8", "#FFF4DC"),
    "蓝": ("#2C4A9A", "#AFC4FF"), "橙": ("#E88A2A", "#FFD0A0"),
}


def E(x, y, z, rx, ry=None, rz=None, rot=None):
    return (x, y, z, rx, ry if ry is not None else rx, rz if rz is not None else rx, rot)


def sit_body(body, extra=()):
    """坐姿四足：身体、大头（头大身小更可爱）、前爪、后腿、手臂。面朝 -Y。"""
    return [E(0, 0.04, 0.30, 0.19, 0.18, 0.24), E(0, -0.03, 0.70, 0.27, 0.24, 0.23),
            E(-0.1, -0.17, 0.08, 0.07, 0.09, 0.08), E(0.1, -0.17, 0.08, 0.07, 0.09, 0.08),
            E(-0.17, 0.0, 0.1, 0.1, 0.15, 0.1), E(0.17, 0.0, 0.1, 0.1, 0.15, 0.1),
            E(-0.18, -0.08, 0.36, 0.06, 0.06, 0.14), E(0.18, -0.08, 0.36, 0.06, 0.06, 0.14)] + list(extra)


def lie_body(extra=()):
    """趴姿：长身子、前伸的头、收着的四爪。面朝 -Y。"""
    return [E(0, 0.05, 0.13, 0.25, 0.33, 0.14), E(0, -0.33, 0.18, 0.17, 0.15, 0.14),
            E(-0.17, -0.18, 0.05, 0.07, 0.1, 0.05), E(0.17, -0.18, 0.05, 0.07, 0.1, 0.05),
            E(-0.18, 0.28, 0.05, 0.08, 0.1, 0.05), E(0.18, 0.28, 0.05, 0.08, 0.1, 0.05)] + list(extra)


def chain(pts, r):
    return [E(p[0], p[1], p[2], r) for p in pts]


ANIMALS = {
    "虎": dict(pose="sit", h=0.66, body=sit_body("虎", [E(-0.14, 0.0, 0.86, 0.06, 0.035, 0.06), E(0.14, 0.0, 0.86, 0.06, 0.035, 0.06)]
                                                    + chain([(0.1, 0.2, 0.08), (0.2, 0.18, 0.1), (0.27, 0.08, 0.14), (0.29, -0.02, 0.2)], 0.05)),
               parts=[("白", [E(0, -0.19, 0.62, 0.11, 0.07, 0.075), E(0, -0.14, 0.5, 0.1, 0.06, 0.06)]),
                      ("深", [E(0, -0.19, 0.8, 0.07, 0.02, 0.012), E(0, -0.195, 0.77, 0.05, 0.02, 0.01),
                              E(-0.21, 0.0, 0.42, 0.02, 0.1, 0.02), E(0.21, 0.0, 0.42, 0.02, 0.1, 0.02),
                              E(-0.22, 0.05, 0.3, 0.02, 0.11, 0.02), E(0.22, 0.05, 0.3, 0.02, 0.11, 0.02),
                              E(-0.21, 0.05, 0.18, 0.02, 0.1, 0.02), E(0.21, 0.05, 0.18, 0.02, 0.1, 0.02),
                              E(0.0, 0.22, 0.45, 0.12, 0.02, 0.02), E(0.0, 0.23, 0.32, 0.13, 0.02, 0.02),
                              E(0.29, -0.02, 0.26, 0.045)]),
                      ("粉", [E(0, -0.255, 0.66, 0.03, 0.015, 0.02)])],
               eyes=[(-0.08, -0.17, 0.72), (0.08, -0.17, 0.72)]),
    "龙": dict(pose="sit", h=0.7, body=sit_body("龙", [E(0, -0.2, 0.64, 0.13, 0.13, 0.09)]
                                                    + chain([(0.08, 0.2, 0.08), (0.18, 0.24, 0.1), (0.27, 0.16, 0.12), (0.32, 0.04, 0.15)], 0.055)),
               parts=[("米", [E(0, -0.12, 0.3, 0.15, 0.07, 0.2)]),
                      ("红", [E(0, 0.15, 0.82, 0.04, 0.07, 0.08), E(0, 0.19, 0.62, 0.045, 0.07, 0.08), E(0, 0.21, 0.42, 0.045, 0.07, 0.08),
                              E(0, 0.2, 0.22, 0.04, 0.07, 0.07), E(-0.17, 0.06, 0.8, 0.05, 0.08, 0.06),
                              E(0.17, 0.06, 0.8, 0.05, 0.08, 0.06), E(0.31, 0.02, 0.18, 0.06)]),
                      ("米", chain([(-0.08, 0.0, 0.84), (-0.087, 0.017, 0.873), (-0.083, 0.033, 0.893)], 0.03)   # v6b：角改短，减面后不散成珠子
                       + chain([(0.08, 0.0, 0.84), (0.087, 0.017, 0.873), (0.083, 0.033, 0.893)], 0.03))],
               eyes=[(-0.09, -0.15, 0.76), (0.09, -0.15, 0.76)]),
    "马": dict(pose="sit", h=0.72, body=sit_body("马", [E(0, -0.06, 0.78, 0.15, 0.16, 0.18), E(-0.08, 0.02, 0.98, 0.035, 0.03, 0.08),
                                                     E(0.08, 0.02, 0.98, 0.035, 0.03, 0.08)]),
               parts=[("米", [E(0, -0.21, 0.66, 0.12, 0.11, 0.1)]),
                      ("深", chain([(0, 0.1, 0.96), (0, 0.15, 0.84), (0, 0.18, 0.7), (0, 0.2, 0.56)], 0.06)
                       + chain([(0, 0.24, 0.16), (0.05, 0.31, 0.08), (0.1, 0.33, 0.03)], 0.05)
                       + [E(0, -0.2, 0.92, 0.05, 0.06, 0.04)])],
               eyes=[(-0.1, -0.13, 0.84), (0.1, -0.13, 0.84)]),
    "猴": dict(pose="sit", h=0.66, body=sit_body("猴", [E(-0.2, -0.2, 0.22, 0.06, 0.06, 0.16), E(0.2, -0.2, 0.22, 0.06, 0.06, 0.16)]
                                                    + chain([(0.0, 0.22, 0.08), (0.14, 0.3, 0.12), (0.24, 0.24, 0.24), (0.22, 0.14, 0.34)], 0.04)),
               parts=[("米", [E(0, -0.17, 0.66, 0.16, 0.06, 0.15), E(-0.23, 0.0, 0.7, 0.05, 0.05, 0.07),
                              E(0.23, 0.0, 0.7, 0.05, 0.05, 0.07), E(0, -0.15, 0.3, 0.13, 0.05, 0.14)])],
               eyes=[(-0.07, -0.21, 0.71), (0.07, -0.21, 0.71)]),
    "狗": dict(pose="sit", h=0.62, body=sit_body("狗", chain([(0.0, 0.22, 0.1), (0.06, 0.3, 0.16)], 0.05)),
               parts=[("米", [E(0, -0.21, 0.62, 0.11, 0.09, 0.075), E(0, -0.12, 0.38, 0.13, 0.05, 0.16)]),
                      ("深", [E(-0.2, 0.0, 0.66, 0.05, 0.08, 0.15), E(0.2, 0.0, 0.66, 0.05, 0.08, 0.15),
                              E(0, -0.3, 0.65, 0.035, 0.025, 0.025)])],
               eyes=[(-0.08, -0.18, 0.72), (0.08, -0.18, 0.72)]),
    "牛": dict(pose="lie", h=0.24, body=lie_body([E(-0.2, -0.3, 0.22, 0.07, 0.035, 0.04), E(0.2, -0.3, 0.22, 0.07, 0.035, 0.04)]
                                                + chain([(0.0, 0.38, 0.12), (0.06, 0.44, 0.08)], 0.035)),
               parts=[("米", [E(0, -0.46, 0.14, 0.12, 0.07, 0.08), E(-0.12, -0.3, 0.3, 0.045, 0.035, 0.05),
                              E(0.12, -0.3, 0.3, 0.045, 0.035, 0.05), E(-0.16, -0.31, 0.34, 0.03),
                              E(0.16, -0.31, 0.34, 0.03), E(0.12, 0.05, 0.25, 0.1, 0.12, 0.03)]),
                      ("粉", [E(-0.04, -0.52, 0.14, 0.018), E(0.04, -0.52, 0.14, 0.018)])],
               eyes=[(-0.08, -0.44, 0.23), (0.08, -0.44, 0.23)]),
    "猪": dict(pose="lie", h=0.24, body=lie_body([E(-0.11, -0.28, 0.3, 0.05, 0.03, 0.06), E(0.11, -0.28, 0.3, 0.05, 0.03, 0.06)]
                                                + chain([(0.0, 0.38, 0.14), (0.04, 0.42, 0.18), (0.0, 0.44, 0.2)], 0.025)),
               parts=[("粉", [E(0, -0.47, 0.17, 0.075, 0.035, 0.06), E(-0.11, -0.3, 0.34, 0.03, 0.02, 0.03),
                              E(0.11, -0.3, 0.34, 0.03, 0.02, 0.03)]),
                      ("深", [E(-0.025, -0.5, 0.17, 0.012), E(0.025, -0.5, 0.17, 0.012)])],
               eyes=[(-0.08, -0.43, 0.24), (0.08, -0.43, 0.24)]),
    "鼠": dict(pose="sit", h=0.34, body=[E(0, 0.02, 0.22, 0.17, 0.18, 0.2), E(0, -0.1, 0.44, 0.14, 0.13, 0.12),
                                          E(0, -0.22, 0.4, 0.06, 0.08, 0.05), E(-0.1, -0.12, 0.06, 0.05, 0.07, 0.05),
                                          E(0.1, -0.12, 0.06, 0.05, 0.07, 0.05), E(-0.12, -0.1, 0.27, 0.04, 0.04, 0.08),
                                          E(0.12, -0.1, 0.27, 0.04, 0.04, 0.08)],
               parts=[("粉", [E(-0.13, 0.0, 0.58, 0.07, 0.015, 0.07), E(0.13, 0.0, 0.58, 0.07, 0.015, 0.07),
                              E(0, -0.29, 0.41, 0.02)] + chain([(0.0, 0.2, 0.05), (0.1, 0.3, 0.04), (0.2, 0.34, 0.05), (0.3, 0.32, 0.07)], 0.018)),
                      ("鼠", [E(-0.13, 0.015, 0.58, 0.09, 0.025, 0.09), E(0.13, 0.015, 0.58, 0.09, 0.025, 0.09)])],
               eyes=[(-0.06, -0.21, 0.48), (0.06, -0.21, 0.48)]),
    "鸡": dict(pose="sit", h=0.36, body=[E(0, 0.03, 0.22, 0.17, 0.2, 0.18), E(0, -0.08, 0.46, 0.11, 0.11, 0.11),
                                          E(-0.16, 0.04, 0.25, 0.04, 0.14, 0.1), E(0.16, 0.04, 0.25, 0.04, 0.14, 0.1)],
               parts=[("红", [E(0, -0.08, 0.6, 0.03, 0.04, 0.04), E(0, -0.03, 0.61, 0.03, 0.04, 0.045), E(0, 0.02, 0.59, 0.03, 0.035, 0.035),
                              E(0, -0.17, 0.39, 0.025, 0.02, 0.04), E(-0.06, 0.24, 0.42, 0.04, 0.06, 0.14)]),
                      ("蓝", [E(0.0, 0.25, 0.38, 0.04, 0.07, 0.15), E(0.06, 0.24, 0.36, 0.04, 0.06, 0.12)]),
                      ("橙", [E(0, -0.19, 0.46, 0.03, 0.05, 0.022), E(-0.06, -0.08, 0.03, 0.04, 0.06, 0.025),
                              E(0.06, -0.08, 0.03, 0.04, 0.06, 0.025)])],
               eyes=[(-0.06, -0.16, 0.5), (0.06, -0.16, 0.5)]),
    "蛇": dict(pose="coil", h=0.3, body=None, parts=[], eyes=None),
    "虎卧": dict(pose="lie", h=0.5, body=lie_body([E(-0.12, -0.3, 0.32, 0.055, 0.03, 0.055), E(0.12, -0.3, 0.32, 0.055, 0.03, 0.055)]
                                                 + chain([(0.0, 0.38, 0.12), (0.1, 0.45, 0.14), (0.18, 0.47, 0.2), (0.2, 0.44, 0.26)], 0.04)),
                parts=[("白", [E(0, -0.46, 0.14, 0.11, 0.07, 0.075), E(0, -0.4, 0.07, 0.1, 0.06, 0.04)]),
                       ("深", [E(0, -0.12, 0.25, 0.2, 0.025, 0.035), E(0, 0.03, 0.26, 0.21, 0.025, 0.035),
                               E(0, 0.18, 0.25, 0.2, 0.025, 0.035), E(0, 0.3, 0.22, 0.17, 0.025, 0.03),
                               E(0, -0.44, 0.27, 0.06, 0.015, 0.012), E(0, -0.45, 0.245, 0.045, 0.015, 0.01),
                               E(0.2, 0.44, 0.26, 0.042)]),
                       ("粉", [E(0, -0.53, 0.17, 0.03, 0.015, 0.02)])],
                eyes=[(-0.08, -0.44, 0.23), (0.08, -0.44, 0.23)]),
    "熊": dict(pose="sit", h=0.3, body=sit_body("熊", [E(-0.18, 0.0, 0.9, 0.07, 0.035, 0.07), E(0.18, 0.0, 0.9, 0.07, 0.035, 0.07)]),
              parts=[("米", [E(0, -0.24, 0.62, 0.1, 0.07, 0.075), E(0, -0.12, 0.32, 0.12, 0.05, 0.15)]),
                     ("深", [E(0, -0.31, 0.66, 0.035, 0.02, 0.025)])],
              eyes=[(-0.09, -0.2, 0.74), (0.09, -0.2, 0.74)]),
}
PAL["虎卧"] = PAL["虎"]
PAL["熊"] = ("#B5794A", "#F4D6B0")
ZODIAC_ORDER = "鼠牛虎兔龙蛇马羊猴鸡狗猪"


def snake_elems():
    pts = []
    for i in range(56):
        t = i / 55.0
        ang = 2 * math.pi * 2.1 * t
        r = 0.25 - 0.14 * t
        pts.append((r * math.cos(ang), r * math.sin(ang), 0.06 + 0.2 * t))
    body = [E(p[0], p[1], p[2], 0.066 - 0.016 * (i / 55.0)) for i, p in enumerate(pts)]
    hx, hy = 0.0, -0.05
    body += [E(hx, hy, 0.33, 0.06), E(hx, hy - 0.07, 0.39, 0.09, 0.11, 0.07)]
    return body, [("红", chain([(0, -0.19, 0.37), (0, -0.23, 0.36)], 0.014))], [(-0.05, -0.16, 0.43), (0.05, -0.16, 0.43)]


def mb_mesh(name, elems, res=0.022):
    """一组椭球元球 → 网格（不留元球物体）。"""
    mbd = bpy.data.metaballs.new(name)
    mbd.resolution = res
    mbd.render_resolution = res
    mbd.threshold = 0.6
    ob = bpy.data.objects.new(name, mbd)
    bpy.context.scene.collection.objects.link(ob)
    for (x, y, z, rx, ry, rz, rot) in elems:
        el = mbd.elements.new(type="ELLIPSOID")
        R = max(rx, ry, rz) * 1.5
        el.co = (x, y, z)
        el.radius = R
        el.size_x, el.size_y, el.size_z = rx * 1.5 / R, ry * 1.5 / R, rz * 1.5 / R
        el.stiffness = 2.0
        if rot:
            el.rotation = rot
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.metaballs.remove(mbd)
    return me


def _head_shift(els):
    """sit_body 的头加大后，头部附件（口鼻、耳朵、花纹）跟着往前、往上挪。"""
    out = []
    for (x, y, z, rx, ry, rz, rot) in els:
        if z > 0.5 and y < 0.0:
            y -= 0.05
        if z > 0.8:
            z += 0.05
        out.append((x, y, z, rx, ry, rz, rot))
    return out


def make_plush(key, h=None, name=None, target=None):
    """程序做的毛绒生肖：元球合出圆鼓鼓的身体（大头小身子，缝线处自然鼓起），毛绒布 + sheen；
    绣出来的扁圆眼睛（贴着脸面）+ 白色高光点 + 粉腮红。返回物体（原点 = 底面中心）。"""
    spec = ANIMALS[key]
    if spec["pose"] == "coil":
        body, parts, eyes = snake_elems()
    else:
        body, parts, eyes = spec["body"], spec["parts"], spec["eyes"]
        if spec["pose"] == "sit" and len(body) > 8 and body[1][5] > 0.2:      # 用了 sit_body 的大头
            body = body[:8] + _head_shift(body[8:])
            parts = [(ck, _head_shift(els)) for ck, els in parts]
    ck0 = "虎" if key == "虎卧" else key
    items = [(mb_mesh("KIDmb_" + key + "_身", body), plush_mat(ck0, *PAL[key]))]
    for i, (ck, els) in enumerate(parts):
        items.append((mb_mesh("KIDmb_%s_%d" % (key, i), els, 0.016), plush_mat(ck, *PAL[ck])))
    bm = bmesh.new()
    mats = []
    for me, m in items:
        if m not in mats:
            mats.append(m)
        me.polygons.foreach_set("material_index", [mats.index(m)] * len(me.polygons))
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    if eyes:
        from mathutils.bvhtree import BVHTree
        bm.normal_update()
        tree = BVHTree.FromBMesh(bm)
        for mk in ("眼", "眼光", "腮红"):
            if M[mk] not in mats:
                mats.append(M[mk])

        def disc(c, nrm, r, sc, mk):
            R = Vector((0, -1, 0)).rotation_difference(nrm).to_matrix().to_4x4()
            res = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=r,
                                            matrix=Matrix.Translation(c) @ R @ Matrix.Diagonal((sc[0], sc[1], sc[2], 1)))
            for f in {f for v in res["verts"] for f in v.link_faces}:
                f.material_index = mats.index(M[mk])
        for (ex, ey, ez) in eyes:
            hit = tree.ray_cast(Vector((ex, -5.0, ez)), Vector((0, 1, 0)))
            if hit[0] is None:
                continue
            loc, nrm = hit[0], hit[1].normalized()
            R = Vector((0, -1, 0)).rotation_difference(nrm).to_matrix()
            disc(loc + nrm * 0.003, nrm, 0.036, (1.0, 0.3, 1.25), "眼")              # 绣的扁圆眼
            disc(loc + nrm * 0.013 + R @ Vector((-0.011, 0, 0.018)), nrm, 0.011, (1, 0.4, 1), "眼光")
            if spec["pose"] == "sit" and key not in ("鸡",):                          # 粉腮红
                cx = ex + (0.06 if ex > 0 else -0.06)
                hit2 = tree.ray_cast(Vector((cx, -5.0, ez - 0.075)), Vector((0, 1, 0)))
                if hit2[0] is not None:
                    n2 = hit2[1].normalized()
                    disc(hit2[0] + n2 * 0.002, n2, 0.032, (1.3, 0.22, 0.85), "腮红")
    # 统一缩放到目标高度、底面中心为原点
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    s = (h or spec["h"]) / (max(zs) - min(zs))
    cx, cy, z0 = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, min(zs)
    for v in bm.verts:
        v.co = Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - z0) * s * 0.94))
    me = bpy.data.meshes.new("KID_毛绒_" + key)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(name or ("KID_毛绒生肖_" + key), me)
    COLL.objects.link(o)
    tg = target or (2600 if spec["pose"] != "lie" else 2400)
    if key in ("鼠", "鸡", "蛇") and not target:
        tg = 1800
    if LOW:
        tg = int(tg * 0.15)
    target = tg
    ntri = sum(len(p.vertices) - 2 for p in me.polygons)
    if ntri > target:
        md = o.modifiers.new("减面", "DECIMATE")
        md.ratio = target / ntri
        kit.apply_modifiers(o)
    o.data.validate()
    kit.uv_world_box(o)
    return o


def decimate_to(o, target):
    """把物体（及共用这份网格的所有物体）减面到约 target 个三角形：换成新网格，旧网格不动。"""
    me = o.data
    nt = sum(len(p.vertices) - 2 for p in me.polygons)
    if nt <= target:
        return
    tmpc = bpy.data.collections.new("KID_tmp_dec1")
    bpy.context.scene.collection.children.link(tmpc)
    t = bpy.data.objects.new("tmpdec", me)
    tmpc.objects.link(t)
    md = t.modifiers.new("dec", "DECIMATE")
    md.ratio = target / nt
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(t.evaluated_get(dg))
    bpy.data.objects.remove(t, do_unlink=True)
    bpy.data.collections.remove(tmpc)
    new.name = me.name + "_减面"
    new.validate()
    o.data = new


def lib_eyes(o, kind):
    """给素材库的兔、羊补绣眼（扁圆 + 白高光）和粉腮红，和程序做的十只一样；兔子原来一只叉叉缝线眼被盖住。
    在物体自己的网格坐标里找头（兔：身高 42%~60% 那一段，眼在 50%；羊：最前面 30%），从正前方（-Y）往脸上打射线定位，
    绣眼正好压在素材原来的眼睛上。"""
    from mathutils.bvhtree import BVHTree
    me = o.data
    vs = [v.co.copy() for v in me.vertices]
    xs, ys, zs = [v.x for v in vs], [v.y for v in vs], [v.z for v in vs]
    H, z0, D = max(zs) - min(zs), min(zs), max(ys) - min(ys)
    if kind == "兔":
        # 第三版复看：50%~74% 那段其实是耳朵根，眼睛打到了耳朵上。原眼（一只纽扣、一只叉叉）在身高 50% 处，头是 42%~60%
        band = [v for v in vs if z0 + 0.42 * H <= v.z <= z0 + 0.60 * H]
    else:
        band = [v for v in vs if v.y <= min(ys) + 0.3 * D]
    bx, bz = [v.x for v in band], [v.z for v in band]
    cx, hw = (max(bx) + min(bx)) / 2, (max(bx) - min(bx)) / 2
    if kind == "兔":
        ez, off, er = z0 + 0.50 * H, 0.36, 0.20 * hw        # 盖住原来的纽扣眼和叉叉眼
    else:
        ez, off, er = min(bz) + (max(bz) - min(bz)) * 0.585, 0.19, 0.13 * hw   # 正好盖住羊原来的两颗小黑眼，不再是四只眼
    tree = BVHTree.FromPolygons(vs, [list(p.vertices) for p in me.polygons])
    mb = MB()

    def disc(c, nrm, r, sc_, m):
        R = Vector((0, -1, 0)).rotation_difference(nrm).to_matrix().to_4x4()
        res = bmesh.ops.create_uvsphere(mb.bm, u_segments=10, v_segments=6, radius=r,
                                        matrix=Matrix.Translation(c) @ R @ Matrix.Diagonal((sc_[0], sc_[1], sc_[2], 1)))
        mb.bm.normal_update()
        mb._finish_geom(res["verts"], m)
    for sgn in (-1, 1):
        ex = cx + sgn * off * hw
        h = tree.ray_cast(Vector((ex, min(ys) - 1.0, ez)), Vector((0, 1, 0)))
        if h[0] is None:
            continue
        loc, nrm = h[0], h[1].normalized()
        R3 = Vector((0, -1, 0)).rotation_difference(nrm).to_matrix()
        disc(loc + nrm * er * 0.08, nrm, er, (1.0, 0.3, 1.25), M["眼"])
        if LOW:
            continue                     # 手机版只留眼睛
        disc(loc + nrm * er * 0.35 + R3 @ Vector((-0.3 * er, 0, 0.5 * er)), nrm, er * 0.3, (1, 0.4, 1), M["眼光"])
        h2 = tree.ray_cast(Vector((cx + sgn * 0.48 * hw, min(ys) - 1.0, ez - 0.30 * hw)), Vector((0, 1, 0)))
        if h2[0] is not None:
            n2 = h2[1].normalized()
            disc(h2[0] + n2 * 0.002, n2, 0.15 * hw, (1.3, 0.22, 0.85), M["腮红"])
    eo = mb.obj(o.name + "_绣眼")
    if eo is None:
        return None
    eo.parent = o
    eo.matrix_parent_inverse = Matrix.Identity(4)
    eo.location = (0, 0, 0)
    kit.tag(eo, room=ROOM, role="trim", float_ok=True, label_zh="绣眼和腮红")
    return eo


def drop(o, x, y, rot, sink=0.015, floor_z=None, z_from=None):
    """把物体落到下面东西的顶上（射线取最高点），微微压进去一点（毛绒挤压）。"""
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    hide = o.hide_viewport
    o.location = (x, y, 50.0)
    o.rotation_euler = (0, 0, math.radians(rot))
    bpy.context.view_layer.update()
    dims = o.dimensions
    best = floor_z if floor_z is not None else Z0
    R = Matrix.Rotation(math.radians(rot), 3, "Z")
    for fx, fy in ((0, 0), (0.5, 0.5), (-0.5, 0.5), (0.5, -0.5), (-0.5, -0.5), (0.3, 0.3), (-0.3, -0.3)):
        p = R @ Vector((fx * dims.x, fy * dims.y, 0))
        hit, loc, nrm, idx, ob, _ = sc.ray_cast(dg, Vector((x + p.x, y + p.y, z_from or (Z0 + 1.4))), Vector((0, 0, -1)))
        if hit and ob is not o and loc.z > best:
            best = loc.z
    o.location = (x, y, best - sink)
    bpy.context.view_layer.update()
    return best


def plush_sofa():
    """十二生肖毛绒玩偶沙发（东墙两窗之间 y 6.3~8.2）：朱红漆木底座 + 骨架 + 香槟金坐垫，
    座面两只趴着的（牛、猪），靠背五只坐着的（虎、龙、马、猴、狗），两头扶手（羊、兔，素材库），顶上三只小的（鼠、鸡、蛇）。坐面高约 0.42。"""
    # 第二版：玩偶本身堆成沙发。靠背 = 三只大号坐着的（龙、马、狗，0.72 m）后仰挤着 + 上面再压两只（猴、羊）；
    # 两头扶手 = 趴着的大牛、大老虎（0.5 高、约 0.95 长）；中间大毛绒坐垫空出来（1.10×0.78，能坐两三个小孩），坐面 0.42；
    # 小的塞在角落和靠背缝里：鼠（坐垫角）、鸡（牛背上）、猪（老虎背上）、蛇（盘在靠背顶）、兔（靠背北角探头）。
    # 第四版（安全补丁）：东墙两扇低窗 OF2_100（y 4.575~6.175）、OF2_101（y 8.325~9.925），窗台 0.5。
    # 窗前范围按合装判法 = 窗宽两边各放 0.2、墙内皮往屋里 0.6，即 y ≤6.375、y ≥8.125 两段里不放高 >0.3 的东西。
    # 沙发缩到 y 6.40~8.10（只占两窗之间的实墙段），玩偶 y 向按中心 7.25 收 0.85/0.95，最后再把出界的推回来。
    x0, x1, y0, y1 = 22.45, 23.66, 6.40, 8.10
    YC, YK = 7.25, 0.85 / 0.95

    def Y(y):
        return YC + (y - YC) * YK
    zb = Z0 + 0.12                    # 底座顶
    mb = MB()
    mb.box(((x0 + x1) / 2, (y0 + y1) / 2, Z0 + 0.03 + 0.045), (x1 - x0, y1 - y0, 0.09), 0, M["朱红"])
    for x in (x0 + 0.06, x1 - 0.06):
        for y in (y0 + 0.06, y1 - 0.06):
            mb.box((x, y, Z0 + 0.015), (0.07, 0.07, 0.03), 0, M["木"])
    mb.box((x0 - 0.004, (y0 + y1) / 2, Z0 + 0.115), (0.008, y1 - y0, 0.01), 0, M["金"])
    fz = dict(a=Vector((x0 - 0.009, y1)), d=Vector((0, -1)), n=Vector((-1, 0)), L=y1 - y0)
    frieze_quads(mb, fz, 0, fz["L"], Z0 + 0.04, Z0 + 0.10, 0.0, 0.12)
    mb.box((x1 - 0.03, (y0 + y1) / 2, zb + 0.3), (0.05, y1 - y0, 0.6), 0, M["朱红"])     # 藏在玩偶后的靠背骨架
    mb.obj("KID_玩偶沙发_底座骨架", room=ROOM, collide=True, label_zh="玩偶沙发底座")
    seat_m = plush_mat("坐垫", "#D9B46A", "#FFF2CC")
    # 第三版：坐垫不是一块方海绵——2×3 个毛绒鼓包用元球合在一起，鼓包之间自然压出凹缝，缝交点钉金色拉扣
    els = [E((i - 0.5) * 0.36, (j - 1) * 0.37, 0.0, 0.25, 0.23, 0.15) for i in range(2) for j in range(3)]
    me = mb_mesh("KIDmb_坐垫", els, 0.04 if LOW else 0.022)
    vs = me.vertices
    xs_ = [v.co.x for v in vs]
    ys_ = [v.co.y for v in vs]
    zs_ = [v.co.z for v in vs]
    sx, sy, sz = 0.80 / (max(xs_) - min(xs_)), 1.00 / (max(ys_) - min(ys_)), 0.30 / (max(zs_) - min(zs_))
    cxm, cym, zm = (max(xs_) + min(xs_)) / 2, (max(ys_) + min(ys_)) / 2, min(zs_)
    for v in vs:
        v.co = Vector(((v.co.x - cxm) * sx, (v.co.y - cym) * sy, (v.co.z - zm) * sz))
    me.materials.append(seat_m)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    cush = bpy.data.objects.new("KID_玩偶沙发_大坐垫", me)
    COLL.objects.link(cush)
    decimate_to(cush, 220 if LOW else 2200)
    cush.location = (22.86, 7.25, zb - 0.006)
    kit.uv_world_box(cush)
    kit.tag(cush, room=ROOM, collide=True, label_zh="玩偶沙发坐垫（毛绒鼓包，能坐两三个小孩）", clickable=True)
    if not LOW:
        from mathutils.bvhtree import BVHTree
        bpy.context.view_layer.update()
        tree = BVHTree.FromPolygons([cush.matrix_world @ v.co for v in cush.data.vertices],
                                    [list(p.vertices) for p in cush.data.polygons])
        bt = MB()
        for (bx, by) in ((22.86, 7.25 - 0.165), (22.86, 7.25 + 0.165)):
            h = tree.ray_cast(Vector((bx, by, zb + 1.0)), Vector((0, 0, -1)))
            if h[0] is not None:
                bt.sphere((bx, by, h[0].z - 0.004), 0.02, M["金"], 10, 6, (1, 1, 0.6))
        bo = bt.obj("KID_玩偶沙发_坐垫拉扣", room=ROOM)
        if bo:
            kit.tag(bo, float_ok=True)
    made = {}

    def settle(o, zfloor, sink):
        bpy.context.view_layer.update()
        mw = o.matrix_world
        mz = min((mw @ v.co).z for v in o.data.vertices)
        o.location.z += (zfloor - sink) - mz

    def tagz(o, key, zk):
        kit.tag(o, room=ROOM, label_zh="毛绒玩偶·" + zk, clickable=True, x_zodiac=ZODIAC_ORDER.index(zk) + 1,
                x_group="十二生肖玩偶沙发")

    def put(key, x, y, rot, h=None, scale=(1, 1, 1), tilt=0.0, on_pile=False, sink=0.015, zk=None):
        o = make_plush(key, h=h)
        o.scale = scale
        if on_pile:
            drop(o, x, y, rot, sink)
            kit.tag(o, float_ok=True)    # 压在下面玩偶身上：检查只打 5 个固定点，打不到弧形头背
        else:
            o.location = (x, y, zb)
            o.rotation_euler = (math.radians(tilt), 0, math.radians(rot))
            settle(o, zb, sink)
            if tilt:
                kit.tag(o, float_ok=True)    # 后仰靠墙，底面不平，靠最低点落在底座上
        tagz(o, key, zk or key)
        made[zk or key] = o
        return o
    # 两头扶手：趴着的大牛（南）、大老虎（北），头朝房间
    for o in (put("牛", 22.98, Y(6.52), -90, h=0.5, scale=(0.62, 0.85, 1.0)),
              put("虎卧", 22.98, Y(7.98), -90, h=0.5, scale=(0.62, 0.85, 1.0), zk="虎")):
        kit.tag(o, float_ok=True)    # 趴着：靠四只爪子落在底座上，肚子下面悬空，检查的 5 个点打在肚子下
    made["虎"].name = "KID_毛绒生肖_虎"
    # 第四版：牛、虎两头不许出底座（出了就进窗前范围），先推回来，再往上堆别的
    for o, sgn in ((made["牛"], 1), (made["虎"], -1)):
        bpy.context.view_layer.update()
        ys_o = [(o.matrix_world @ v.co).y for v in o.data.vertices]
        if sgn > 0 and min(ys_o) < y0 + 0.01:
            o.location.y += y0 + 0.01 - min(ys_o)
        if sgn < 0 and max(ys_o) > y1 - 0.01:
            o.location.y -= max(ys_o) - (y1 - 0.01)
    # 靠背：三只大号坐着的，后仰、互相挤着
    for key, y, r in (("龙", 6.90, -84), ("马", 7.25, -90), ("狗", 7.60, -96)):
        put(key, 23.40, Y(y), r, h=0.74, scale=(1.0, 1.0, 0.95), tilt=-9)
    # 靠背上面再压两只
    put("猴", 23.48, Y(7.07), -90, h=0.5, on_pile=True, sink=0.04)
    sheep = place("plush_sheep", (23.48, Y(7.45), Z0 + 2.0), -90, 1.5, name="KID_毛绒生肖_羊")
    decimate_to(sheep, 500 if LOW else 4000)
    drop(sheep, 23.48, Y(7.45), -90, 0.04)
    kit.tag(sheep, float_ok=True)
    tagz(sheep, "羊", "羊")
    lib_eyes(sheep, "羊")
    # 小的塞角落和缝
    put("鸡", 23.28, made["牛"].location.y - 0.04, -90, h=0.32, on_pile=True, sink=0.03)
    put("猪", 23.28, made["虎"].location.y + 0.04, -90, h=0.22, on_pile=True, sink=0.03)
    put("蛇", 23.52, 7.26, -90, h=0.26, on_pile=True, sink=0.04)
    put("鼠", 22.62, Y(6.84) + 0.03, -60, h=0.28, on_pile=True, sink=0.03)
    rab = place("plush_rabbit", (23.5, Y(7.86), Z0 + 2.0), -100, 1.1, name="KID_毛绒生肖_兔")
    decimate_to(rab, 500 if LOW else 4000)
    drop(rab, 23.5, Y(7.86), -100, 0.05)
    kit.tag(rab, float_ok=True)
    tagz(rab, "兔", "兔")
    lib_eyes(rab, "兔")
    # 第四版：所有玩偶 y 向都收在底座 y0~y1 以内（不进两扇低窗的窗前范围），出界的平推回来
    for o in list(made.values()) + [sheep, rab]:
        bpy.context.view_layer.update()
        ys_o = [(o.matrix_world @ v.co).y for v in o.data.vertices]
        if min(ys_o) < y0 + 0.005:
            o.location.y += y0 + 0.005 - min(ys_o)
        elif max(ys_o) > y1 - 0.005:
            o.location.y -= max(ys_o) - (y1 - 0.005)
    # 座面高（坐垫顶）
    bpy.context.view_layer.update()
    seat = [max((cush.matrix_world @ Vector(c)).z for c in cush.bound_box) - Z0]
    kit.log("玩偶沙发座面高（坐垫顶，离地）：%s" % ", ".join("%.3f" % s for s in seat))
    return seat


# =========================================================================== 5. 博古架（暗门）、珍宝
def treasure_protos():
    """宝贝原型（链接复制成实例）：青花瓶、梅瓶、金元宝、朱漆盒、白玉璧、铜鼎、小宝塔、红珊瑚。"""
    P = {}
    hold = bpy.data.collections.new("KID_宝贝原型")   # 不链接进场景
    global COLL
    keep = COLL
    COLL = hold
    o = kit.lathe([(0, 0), (0.05, 0), (0.06, 0.02), (0.1, 0.12), (0.095, 0.2), (0.045, 0.27), (0.04, 0.32), (0.055, 0.34), (0, 0.34)],
                  16, (0, 0, 0), mat=M["瓷白"], name="KID_宝_青花瓶", coll=hold)
    band = kit.lathe([(0.1015, 0.1), (0.1045, 0.13), (0.1025, 0.17), (0.0985, 0.2)], 16, (0, 0, 0), mat=M["钴蓝"],
                     name="tmp", coll=hold)
    P["青花瓶"] = join([o, band], "KID_宝_青花瓶")
    o = kit.lathe([(0, 0), (0.04, 0), (0.05, 0.03), (0.08, 0.2), (0.07, 0.25), (0.03, 0.28), (0.025, 0.3), (0, 0.3)], 16,
                  (0, 0, 0), mat=M["钴蓝"], name="KID_宝_梅瓶", coll=hold)
    P["梅瓶"] = o
    mbx = MB()
    mbx.box((0, 0, 0.03), (0.12, 0.07, 0.04), 0, M["金"])
    mbx.sphere((0, 0, 0.06), 0.035, M["金"], 10, 6, (1, 0.8, 0.9))
    mbx.box((-0.055, 0, 0.055), (0.03, 0.07, 0.03), 0, M["金"])
    mbx.box((0.055, 0, 0.055), (0.03, 0.07, 0.03), 0, M["金"])
    P["元宝"] = mbx.obj("KID_宝_金元宝")
    mbx = MB()
    mbx.box((0, 0, 0.05), (0.22, 0.16, 0.1), 0, M["朱红"])
    mbx.box((0, 0, 0.105), (0.23, 0.17, 0.02), 0, M["金"])
    mbx.box((0, -0.081, 0.06), (0.04, 0.005, 0.04), 0, M["金"])
    P["漆盒"] = mbx.obj("KID_宝_朱漆盒")
    mbx = MB()
    mbx.cyl((0, 0.009, 0.1), 0.1, 0.018, M["汉白玉"], 24, rot=Matrix.Rotation(math.radians(90), 4, "X"))
    mbx.box((0, 0.0, 0.01), (0.08, 0.05, 0.02), 0, M["木"])
    P["玉璧"] = mbx.obj("KID_宝_白玉璧")
    mbx = MB()
    mbx.cyl((0, 0, 0.05), 0.08, 0.1, M["铜"], 20, r2=0.09)
    for k in range(3):
        a = 2 * math.pi * k / 3
        mbx.cyl((0.06 * math.cos(a), 0.06 * math.sin(a), 0), 0.012, 0.06, M["铜"], 8)
    mbx.box((-0.07, 0, 0.17), (0.015, 0.04, 0.05), 0, M["铜"])
    mbx.box((0.07, 0, 0.17), (0.015, 0.04, 0.05), 0, M["铜"])
    P["铜鼎"] = mbx.obj("KID_宝_铜鼎")
    mbx = MB()
    for i in range(5):
        r = 0.07 - i * 0.011
        mbx.cyl((0, 0, i * 0.06), r, 0.045, M["朱红"], 8)
        mbx.cyl((0, 0, i * 0.06 + 0.045), r + 0.02, 0.015, M["金"], 8)
    mbx.cyl((0, 0, 0.3), 0.006, 0.08, M["金"], 6)
    P["宝塔"] = mbx.obj("KID_宝_小宝塔")
    mbx = MB()
    rr = random.Random(5)
    mbx.cyl((0, 0, 0), 0.05, 0.03, M["木"], 12)
    for k in range(9):
        a = rr.uniform(0, 6.28)
        h = rr.uniform(0.08, 0.2)
        mbx.seg((0, 0, 0.03), (0.06 * math.cos(a), 0.06 * math.sin(a), 0.03 + h), 0.016, 0.016, M["朱红"])
    P["珊瑚"] = mbx.obj("KID_宝_红珊瑚")
    COLL = keep
    for o in P.values():
        kit.apply_modifiers(o)
    return P


def join(objs, name):
    bm = bmesh.new()
    mats = []
    for o in objs:
        me = o.data
        loc = o.matrix_world
        for p in me.polygons:
            pass
        tmp = me.copy()
        tmp.transform(loc)
        for i, m in enumerate(me.materials):
            if m not in mats:
                mats.append(m)
        remap = [mats.index(m) for m in me.materials]
        tmp.polygons.foreach_set("material_index", [remap[p.material_index] for p in tmp.polygons])
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    COLL.objects.link(o)
    return o


def put_treasure(P, key, loc, rot=0.0, scale=1.0, parent=None):
    o = kit.dup(P[key], loc, rot, (scale, scale, scale), name="KID_宝贝_" + key)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    COLL.objects.link(o)
    if parent is not None:
        bpy.context.view_layer.update()
        mw = o.matrix_world.copy()
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
        o.matrix_world = mw
    return o


def bogu_unit(mb, L, H, D, seed, shelves_out, dx=0.0, ov=(0.02, 0.02)):
    """博古架一段的局部几何（原点：背板左下角，沿 +X 长 L，往 -Y 深 D）。shelves_out 收集 (x, y, z, 宽) 放宝贝的格。
    ov = 顶冠左右挑出（挨着暗门的一侧给 0，免得门转动时顶冠相碰）。"""
    r = random.Random(seed)
    t = 0.028
    mb.box((dx + L / 2, -0.008, H / 2), (L, 0.016, H), 0, M["墙"])
    mb.box((dx + t / 2, -D / 2, H / 2), (t, D, H), 0, M["木"])
    mb.box((dx + L - t / 2, -D / 2, H / 2), (t, D, H), 0, M["木"])
    mb.box((dx + L / 2, -D / 2, H - t / 2), (L, D, t), 0, M["木"])
    cx_c, lc = dx + (L + ov[1] - ov[0]) / 2, L + ov[0] + ov[1]
    mb.box((cx_c, -D / 2 - 0.01, H + 0.03), (lc, D + 0.04, 0.06), 0, M["朱红"])
    mb.box((cx_c, -D - 0.03, H + 0.03), (lc, 0.005, 0.03), 0, M["金"])
    # 底柜
    hb = 0.42
    mb.box((dx + L / 2, -D / 2, hb), (L, D, t), 0, M["木"])
    mb.box((dx + L / 2, -D + 0.01, hb / 2 + 0.01), (L - 2 * t, 0.02, hb - 0.02), 0, M["朱红"])
    mb.box((dx + L / 2, -D - 0.002, hb / 2 + 0.05), (0.08, 0.01, 0.02), 0, M["铜"])
    # 博古格：随机竖分 + 每列错开的横板
    ncol = max(1, int(round(L / 0.45)))
    xs = [dx + t / 2 + (L - t) * i / ncol for i in range(ncol + 1)]
    for i in range(1, ncol):
        mb.box((xs[i], -D / 2, (hb + H) / 2), (t, D, H - hb), 0, M["木"])
    for i in range(ncol):
        z = hb
        while True:
            hstep = r.choice((0.36, 0.42, 0.5))
            z2 = z + hstep
            if z2 > H - 0.25:
                break
            mb.box(((xs[i] + xs[i + 1]) / 2, -D / 2, z2), (xs[i + 1] - xs[i], D, t), 0, M["木"])
            shelves_out.append(((xs[i] + xs[i + 1]) / 2, -D / 2, z + t / 2, xs[i + 1] - xs[i], hstep))
            # 偶尔一块错开的小竖板（博古格的味道）
            if r.random() < 0.35:
                xm = xs[i] + (xs[i + 1] - xs[i]) * r.uniform(0.35, 0.65)
                del xm                      # v6：上下不挨板的短隔板去掉
            z = z2
        shelves_out.append(((xs[i] + xs[i + 1]) / 2, -D / 2, z + t / 2, xs[i + 1] - xs[i], H - z - t))


def place_bogu(name, a, d2, n2, L, H, D, seed, P, label, door=None, strap=False):
    """把一段博古架放到墙面 a（内皮）上，沿 d 长 L，朝房间 n。door=(s0, s1)：这段里做成暗门（单独物体，原点在铰链）。
    strap=True（第四版 v4b，藏宝阁 2.36 m 高架）：顶部后沿加铜色防倾倒固定件，extras 写 x_note。"""
    d = Vector((d2.x, d2.y, 0))
    n = Vector((n2.x, n2.y, 0))
    ang = math.atan2(d.y, d.x)
    # 局部 -Y 要朝房间：局部 x = d，局部 y = -n
    R = Matrix(((d.x, -n.x, 0), (d.y, -n.y, 0), (0, 0, 1))).to_4x4()
    origin = Vector((a.x, a.y, Z0)) + n * 0.022
    # 改动：暗门铰链在门扇前沿西角（向房间开 80°，门扇只往东、往房间走）。
    # 门扇背面东角离铰链 1.063 m，转到约 21° 时最东到铰链 +1.063；东侧固定架让到门洞东沿外 0.084，转动全程不碰。
    segs = [(0.0, L, (0.02, 0.02))] if door is None else [
        (0.0, door[0], (0.02, 0.0)), (door[0] + 0.004, door[1] - 0.004, (0.0, 0.0)), (door[1] + 0.084, L, (0.0, 0.02))]
    rr = random.Random(seed)
    keys = list(P.keys())
    out = []
    front = D + 0.0325                     # 背板到门扇最前沿（顶冠金线）的深度
    for i, (s0, s1, ov) in enumerate(segs):
        if s1 - s0 < 0.2:
            continue
        mb = MB()
        shelves = []
        bogu_unit(mb, s1 - s0, H, D, seed + i, shelves, ov=ov)
        isdoor = door is not None and i == 1
        if strap and not isdoor:
            # 防倾倒固定件：顶冠上一条铜压片从后沿伸到墙，墙上一块竖片（螺钉进墙）。
            # 竖片露出顶冠 0.22：v4b 第一跑只露 0.08，从地上 1.7 m 看被顶冠前沿挡住，加高到站着看得见。
            # 本地 y：0 = 背板，+0.022 = 墙面（origin 离内皮 0.022），负向朝房间；顶冠顶面 = H + 0.06。
            # v4b 第二跑竖片放在 y +0.020（贴墙面）仍看不见，像是被外壳预览墙吃进去了；改立在背板面上（y −0.003）。
            Ls = s1 - s0
            for xs in [0.12, Ls - 0.12] + ([Ls / 2] if Ls > 1.6 else []):
                mb.box((xs, -0.04, H + 0.062), (0.035, 0.08, 0.004), 0, M["铜"])
                mb.box((xs, -0.003, H + 0.14), (0.04, 0.004, 0.28), 0, M["铜"])
                for zz in (() if LOW else (H + 0.17, H + 0.25)):              # 手机版不做螺钉头（面数预算）
                    mb.box((xs, -0.007, zz), (0.014, 0.004, 0.014), 0, M["黑"])     # 螺钉头
        if isdoor:
            # 门扇不用镜像矩阵（固定架那个矩阵行列式是 −1，网页绕本地 Z 转会反向）：几何沿深度翻过来，
            # 本地 +Y 朝房间、原点在前沿西角，配正常旋转矩阵 R2（x→d，y→n，z→上）。
            o = mb.obj(name + "_暗门")
            bm = bmesh.new()
            bm.from_mesh(o.data)
            for v in bm.verts:
                v.co.y = -v.co.y - front
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()
            R2 = Matrix(((d.x, n.x, 0), (d.y, n.y, 0), (0, 0, 1))).to_4x4()
            o.matrix_world = Matrix.Translation(origin + d * s0 + n * front) @ R2
            shelves = [(x, -y - front, z, w, hh) for (x, y, z, w, hh) in shelves]
        else:
            if strap:          # v6：下面 1.32 m 是光面柜门（按一下弹开），没有踩脚的地方
                Ls, front_ = s1 - s0, D + 0.0325
                nd = max(1, int(round(Ls / 0.55)))
                for k_ in range(nd):
                    w_ = Ls / nd
                    xc = w_ * (k_ + 0.5)
                    mb.box((xc, -front_ - 0.004, 0.66), (w_ - 0.005, 0.012, 1.32), 0, M["朱红"])
                    for zz in (0.14, 1.18):
                        mb.box((xc, -front_ - 0.0105, zz), (w_ - 0.09, 0.001, 0.014), 0, M["金"])
                    for xx in (-1, 1):
                        mb.box((xc + xx * (w_ / 2 - 0.052), -front_ - 0.0105, 0.66), (0.014, 0.001, 1.054), 0, M["金"])
            o = mb.obj("%s_%d" % (name, i))
            o.matrix_world = Matrix.Translation(origin + d * s0) @ R
        if isdoor:
            kit.tag(o, room=ROOM, role="door", anim="door", hinge_axis="z", x_open_deg=80, clickable=True,
                    label_zh="博古架暗门（通藏宝阁）", collide=True,
                    x_hinge="门扇前沿西角（改动），绕本地 Z 正转 0~80°")
        else:
            kit.tag(o, room=label[1], label_zh=label[0], collide=True, clickable=True)
            if strap:
                kit.tag(o, x_note="顶部用防倾倒带固定在墙上")
        bpy.context.view_layer.update()
        for (x, y, z, w, hh) in shelves:
            if rr.random() < (0.97 if LOW else 0.3):
                continue
            k = rr.choice(keys)
            wp = o.matrix_world @ Vector((x + rr.uniform(-0.1, 0.1) * w, y, z + 0.002))
            sc = min(1.0, (hh - 0.04) / 0.36, (w - 0.04) / 0.25)
            if sc < 0.35:
                continue
            put_treasure(P, k, wp, math.degrees(ang) + rr.uniform(-25, 25), sc, parent=o if isdoor else None)
        out.append(o)
    return out


def bogu_all(P):
    # 孩子房南墙 x 20.5~24（内皮），暗门对 OF2_176（x 21.75~22.75）
    faces, inner = room_faces(ROOM)
    f = next(ff for ff in faces if abs(ff["d"].y) < 1e-3 and ff["n"].y > 0.5)   # 南墙（法线朝北）
    s_start = 20.50 - f["a"].x if f["d"].x > 0 else f["a"].x - 23.66
    # 南墙 d 方向：看实际
    if f["d"].x > 0:
        a = Vector((20.50, f["a"].y))
        L = 23.66 - 20.50
        door = (21.75 - 20.50, 22.75 - 20.50)
        dvec = Vector((1, 0))
    else:
        a = Vector((23.66, f["a"].y))
        L = 23.66 - 20.50
        door = (23.66 - 22.75, 23.66 - 21.75)
        dvec = Vector((-1, 0))
    place_bogu("KID_博古架", a, dvec, f["n"], L, 2.45, 0.34, 31, P, ("博古架（放宝贝）", ROOM), door=door)
    # 藏宝阁：一圈博古架（无窗的墙段 + 两道直墙）
    tf, tin = room_faces(TOWER)
    k = 0
    for ff in tf:
        if any(o["kind"] == "window" for o in ff["ops"]):
            continue
        L = ff["L"]
        if L < 0.6:
            continue
        # 旋梯贴着的那段（WF2_019）不放
        mid = (ff["a"] + ff["b"]) / 2
        if (mid - SC).length < 1.3:
            continue
        door = None
        for o in ff["ops"]:
            if o["kind"] == "door":
                door = (o["s"] - o["w"] / 2 - 0.05, o["s"] + o["w"] / 2 + 0.05)
        if door:
            # 暗门那面：门两侧各一段，门洞留空
            for j, (s0, s1) in enumerate(((0.05, door[0]), (door[1], L - 0.05))):
                if s1 - s0 > 0.4:
                    place_bogu("KID_藏宝阁博古架_%d_%d" % (k, j), ff["a"] + ff["d"] * s0, ff["d"], ff["n"], s1 - s0,
                               2.3, 0.3, 50 + k * 7 + j, P, ("藏宝阁博古架", TOWER), strap=True)
        else:
            place_bogu("KID_藏宝阁博古架_%d" % k, ff["a"] + ff["d"] * 0.04, ff["d"], ff["n"], L - 0.08, 2.3, 0.3,
                       50 + k * 7, P, ("藏宝阁博古架", TOWER), strap=True)
        k += 1
    # 暗门藏宝阁那面：朱红门套
    mb = MB()
    for x in (21.73, 22.77):
        mb.box((x, 3.38, Z0 + 1.1), (0.06, 0.04, 2.2), 0, M["朱红"])
    mb.box((22.25, 3.38, Z0 + 2.23), (1.1, 0.04, 0.06), 0, M["朱红"])
    mb.obj("KID_藏宝阁暗门门套", role="trim", room=TOWER)


# =========================================================================== 6. 墙上的：生肖钟、壁画、矮柜、落地宫灯、窗罩、卫生间门套
def zodiac_clock():
    """十二生肖钟（北墙月洞门西侧）：金边、朱红外圈、钟面（图集）、十二盏生肖灯（整点那只亮）、金指针。"""
    cx, cz = 17.2, 7.45
    yf = 10.88
    mb = MB()
    rot = Matrix.Rotation(math.radians(90), 4, "X")   # 圆柱轴朝 -Y（朝房间）
    mb.cyl((cx, yf, cz), 0.62, 0.05, M["金"], 48, rot=rot)
    mb.cyl((cx, yf - 0.05, cz), 0.6, 0.012, M["朱红"], 48, rot=rot)
    n = 48
    r = 0.56
    pts = [(cx + r * math.cos(2 * math.pi * k / n), yf - 0.064, cz + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    f = mb.bm.faces.new([mb.bm.verts.new(Vector(p)) for p in pts])
    f.material_index = mb.mi(M["钟面"])
    u0, v0, u1, v1 = RECT["钟面"]
    for lp in f.loops:
        x, z = lp.vert.co.x, lp.vert.co.z
        lp[mb.uv].uv = (u0 + (u1 - u0) * (0.5 + (x - cx) / (2 * r) * 0.985), v0 + (v1 - v0) * (0.5 + (z - cz) / (2 * r) * 0.985))
    # 指针（时针指午、分针指 12）
    mb.seg((cx, yf - 0.075, cz), (cx, yf - 0.075, cz - 0.3), 0.035, 0.008, M["金"], up=(0, 1, 0))
    mb.seg((cx, yf - 0.082, cz), (cx, yf - 0.082, cz + 0.42), 0.022, 0.008, M["金"], up=(0, 1, 0))
    mb.cyl((cx, yf - 0.09, cz), 0.035, 0.02, M["金"], 16, rot=Matrix.Rotation(math.radians(90), 4, "X"))
    mb.obj("KID_十二生肖钟", role="wall_mounted", room=ROOM, label_zh="十二生肖钟（整点对应生肖亮灯）", clickable=True)
    # 十二盏灯：子在上，顺时针（从房间看）
    for k in range(12):
        a = math.radians(90 - 30 * k)
        x = cx - 0.66 * math.cos(a) * -1
        z = cz + 0.66 * math.sin(a)
        lit = (k == 6)       # 午时（白天检查图）
        o = kit.cylinder(0.045, 0.03, (cx + 0.66 * math.cos(math.radians(90 + 30 * k)) * -1, yf - 0.03, z),
                         (90, 0, 0), mat=M["灯珠亮"] if lit else M["灯珠暗"], name="KID_生肖灯_" + ZODIAC_ORDER[k],
                         segments=12)
        kit.tag(o, role="light", room=ROOM, label_zh="%s时·%s灯" % ("子丑寅卯辰巳午未申酉戌亥"[k], ZODIAC_ORDER[k]),
                x_hour=k, x_zodiac=k + 1, x_lit=int(lit))
    kit.light("point", (cx, yf - 0.4, cz), 6, 2700, size=0.05, name="KID_生肖钟光", room=ROOM)


def mural_and_wall():
    """北墙月洞门东侧：大水法白石拱龛 + 十二兽首水钟（v5）；下面朱漆矮柜；东北角落地宫灯；东窗菱花窗罩；卫生间门套。"""
    KID_v5.dashuifa()
    # 朱漆矮柜
    mb = MB()
    cx, cy = 22.22, 10.60
    mb.box((cx, cy, Z0 + 0.06), (1.7, 0.50, 0.12), 0, M["木"])
    mb.box((cx, cy, Z0 + 0.12 + 0.3), (1.8, 0.52, 0.6), 0, M["朱红"])
    mb.box((cx, cy, Z0 + 0.735), (1.86, 0.56, 0.03), 0, M["木"])
    for i in range(3):
        x = cx - 0.6 + i * 0.6
        mb.box((x, cy - 0.262, Z0 + 0.42), (0.54, 0.008, 0.52), 0, M["枣红"])
        mb.cyl((x, cy - 0.266, Z0 + 0.42), 0.05, 0.006, M["铜"], 16, rot=Matrix.Rotation(math.radians(90), 4, "X"))
    mb.obj("KID_朱漆矮柜", room=ROOM, collide=True, label_zh="朱漆矮柜")
    # 落地宫灯（东北角）
    lamp = MB()
    lx, ly = 23.37, 10.32
    lamp.cyl((lx, ly, Z0), 0.16, 0.04, M["木"], 6)
    lamp.cyl((lx, ly, Z0 + 0.04), 0.022, 1.15, M["朱红"], 10)
    for k in range(6):
        a0 = math.radians(60 * k)
        a1 = math.radians(60 * (k + 1))
        r = 0.2
        p0 = (lx + r * math.cos(a0), ly + r * math.sin(a0))
        p1 = (lx + r * math.cos(a1), ly + r * math.sin(a1))
        lamp.poly([(p0[0], p0[1], Z0 + 1.2), (p1[0], p1[1], Z0 + 1.2), (p1[0], p1[1], Z0 + 1.65), (p0[0], p0[1], Z0 + 1.65)],
                  M["灯罩红"])
        lamp.seg((p0[0], p0[1], Z0 + 1.18), (p0[0], p0[1], Z0 + 1.67), 0.018, 0.018, M["朱红"])
        lamp.seg((p0[0], p0[1], Z0 + 1.67), (lx + 0.3 * math.cos(a0), ly + 0.3 * math.sin(a0), Z0 + 1.74), 0.015, 0.015, M["金"])
    lamp.cyl((lx, ly, Z0 + 1.65), 0.23, 0.03, M["朱红"], 6)
    lamp.cyl((lx, ly, Z0 + 1.16), 0.23, 0.04, M["朱红"], 6)
    lamp.sphere((lx, ly, Z0 + 1.72), 0.04, M["金"], 10, 6)
    lamp.obj("KID_落地宫灯", room=ROOM, label_zh="落地宫灯", clickable=True, collide=True)
    # v4c：落地宫灯同样上下有盖；挪到下盖（1.16）底下、偏开灯杆，20 W、2700 K
    put_light("KID_落地宫灯光", (lx + 0.06, ly, Z0 + 1.12), 20, 2700, 0.05, ROOM, old=(20, (lx, ly, Z0 + 1.42), 2500))
    # 东窗冰裂纹窗罩（窗顶横罩 + 两侧窄条）
    faces, _ = room_faces(ROOM)
    fe = next(ff for ff in faces if abs(ff["d"].x) < 1e-3 and ff["n"].x < -0.5)
    top_proto = None
    side_proto = None
    for o in fe["ops"]:
        if o["kind"] != "window":
            continue
        c = fe["a"] + fe["d"] * o["s"]
        w = o["w"] + 0.24
        if top_proto is None:
            top_proto = lattice_panel("KID_窗罩_冰裂纹", w, 0.42, 3, M["朱红"], M["金"], depth=0.03)
            side_proto = lattice_panel("KID_窗罩边_冰裂纹", 0.12, o["z1"] - 0.42 - (Z0 + 0.9), 5, M["朱红"], M["金"],
                                       depth=0.03)
            t = top_proto
        else:
            t = kit.dup(top_proto, name="KID_窗罩_冰裂纹_2")
        # 局部 +X 沿墙（从房间看左→右 = -Y 方向……东墙法线 -X，从房间看右手 = -Y）
        t.rotation_euler = (0, 0, math.radians(-90))
        t.location = (23.68 - 0.02, c.y + w / 2, o["z1"] - 0.42)
        kit.tag(t, room=ROOM, role="trim", label_zh="冰裂纹窗罩")
        for sgn in (1, -1):
            if side_proto.get("x_used"):
                s = kit.dup(side_proto, name="KID_窗罩边_冰裂纹")
            else:
                s = side_proto
                s["x_used"] = 1
            s.rotation_euler = (0, 0, math.radians(-90))
            yy = c.y + sgn * (o["w"] / 2 + 0.06) + 0.06
            s.location = (23.68 - 0.02, yy, Z0 + 0.9)
            kit.tag(s, room=ROOM, role="trim")
    # 卫生间门套（两面，朱红）
    mb = MB()
    for y, nm in ((3.6 + 0.03, "房间侧"), (3.4 - 0.03, "卫生间侧")):
        for x in (17.80 - 0.04, 18.70 + 0.04):
            mb.box((x, y, Z0 + 1.2 + 0.04), (0.08, 0.04, 2.48), 0, M["朱红"])
        mb.box((18.25, y, Z0 + 2.44), (1.06, 0.045, 0.1), 0, M["朱红"])
        mb.box((18.25, y, Z0 + 2.40), (0.98, 0.05, 0.015), 0, M["金"])
    mb.obj("KID_卫生间门套", role="trim", room=ROOM)
    KID_v5.rug()      # v5：盘金团龙地毯


_DRUM = {}


def drum_stool(loc, rot=0.0, s=1.0, name="KID_鼓凳", room=None, label="鼓凳（圆鼓形，带鼓钉）"):
    """圆鼓凳（绣墩）：朱红漆鼓身中间鼓起，上下金箍，两圈金鼓钉，顶面香槟金缎面坐垫。所有鼓凳共用一份网格。"""
    key = "LOW" if LOW else "HI"
    proto = _DRUM.get(key)
    if proto is None or proto.name not in bpy.data.objects:
        prof = [(0, 0), (0.15, 0), (0.168, 0.035), (0.19, 0.14), (0.198, 0.22), (0.19, 0.30), (0.168, 0.405),
                (0.15, 0.44), (0, 0.44)]
        parts = [kit.lathe(prof, sg(40), (0, 0, 0), mat=M["朱红"], name="tmp_鼓身")]
        for z0 in (0.03, 0.385):
            parts.append(kit.lathe([(0.168, z0), (0.176, z0), (0.176, z0 + 0.028), (0.168, z0 + 0.028)], sg(40),
                                   (0, 0, 0), mat=M["金"], name="tmp_金箍"))
        parts.append(kit.lathe([(0, 0.438), (0.15, 0.438), (0.158, 0.455), (0.13, 0.47), (0, 0.474)], sg(40), (0, 0, 0),
                               mat=M["垫"], name="tmp_坐面"))
        mb = MB()
        for zc, rr in ((0.08, 0.184), (0.36, 0.184)):
            for k in range(18):
                a = 2 * math.pi * k / 18
                rot_m = Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y")
                mb.cyl((rr * math.cos(a), rr * math.sin(a), zc), 0.009, 0.012, M["金"], 6, rot=rot_m)
        parts.append(mb.obj("tmp_鼓钉"))
        proto = join(parts, name)
        _DRUM[key] = proto
        o = proto
        o.location = loc
        o.rotation_euler = (0, 0, math.radians(rot))
        o.scale = (s, s, s)
    else:
        o = kit.dup(proto, loc, rot, (s, s, s), name=name)
    kit.tag(o, room=room or ROOM, label_zh=label, collide=True, clickable=True)
    return o


def center_set():
    """房间中部（第二版补）：云纹地毯上一张朱漆汉白玉面小圆桌 + 三个鼓凳（素材库绣墩），桌上一盆兰花，矮柜上再一盆。
    圆桌在藻井宫灯正下方偏北，离沙发和台阶都留 0.5 m 以上的过道。"""
    cx, cy = 20.71, 7.9      # v7：桌凳往西让 25 厘米，沙发前的路 ≥0.95
    z = Z0 + 0.012
    mb = MB()
    mb.cyl((cx, cy, z + 0.53), 0.36, 0.03, M["汉白玉"], 40)
    mb.cyl((cx, cy, z + 0.47), 0.33, 0.06, M["朱红"], 40)
    mb.cyl((cx, cy, z + 0.465), 0.335, 0.008, M["金"], 40)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        mb.cyl((cx + 0.26 * math.cos(a), cy + 0.26 * math.sin(a), z), 0.025, 0.47, M["朱红"], 10)
    mb.cyl((cx, cy, z + 0.1), 0.28, 0.025, M["朱红"], 32)
    mb.obj("KID_小圆桌", room=ROOM, collide=True, clickable=True, label_zh="小圆桌")
    for a in (60, 120, 270):
        r = math.radians(a)
        dx = 0.04 if a == 270 else 0.0      # v7：沙发前那只只挪 21 厘米，西边给台阶石龛留 0.9
        drum_stool((cx + dx + 0.62 * math.cos(r), cy + 0.62 * math.sin(r), z), a + 90, 0.95)
    orch = place("rf_orchid", (cx + 0.05, cy - 0.05, z + 0.56), 20, 1.1, name="KID_兰花", room=ROOM, label_zh="兰花（真植物）")
    decimate_to(orch, 450 if LOW else 3500)
    orch2 = place("rf_orchid", (17.98, 4.79, Z0 + 0.68), -30, 0.85, name="KID_兰花_矮柜", room=ROOM, label_zh="兰花（真植物）")
    orch2.data = orch.data


# =========================================================================== 7. 孩子卫生间
def bathroom():
    """青花瓷砖、圆形洗手盆（青花瓷碗盆 + 朱漆台）、浴缸、马桶、圆镜、毛巾杆、踏脚凳、吸顶灯。"""
    place("bathtub_freestanding", (16.58, 1.75, Z0), 90, 1.0, name="KID_卫_浴缸", room=BATH, label_zh="浴缸",
              clickable=True, collide=True)
    mb = MB()
    # 浴缸龙头（西墙）
    mb.seg((16.12, 1.75, Z0 + 0.82), (16.3, 1.75, Z0 + 0.82), 0.03, 0.03, M["铜"])
    mb.seg((16.3, 1.75, Z0 + 0.82), (16.3, 1.75, Z0 + 0.74), 0.025, 0.025, M["铜"])
    for y in (1.62, 1.88):
        mb.cyl((16.14, y, Z0 + 0.9), 0.03, 0.05, M["铜"], 12, rot=Matrix.Rotation(math.radians(90), 4, "Y"))
    # 朱漆洗手台（东墙）+ 汉白玉台面
    vx0, vx1, vy0, vy1, h = 19.88, 20.38, 0.95, 1.85, Z0 + 0.72
    mb.box(((vx0 + vx1) / 2, (vy0 + vy1) / 2, (Z0 + 0.1 + h - 0.04) / 2), (vx1 - vx0, vy1 - vy0, h - 0.04 - Z0 - 0.1), 0, M["朱红"])
    mb.box(((vx0 + vx1) / 2, (vy0 + vy1) / 2, Z0 + 0.05), (vx1 - vx0 - 0.04, vy1 - vy0 - 0.04, 0.1), 0, M["木"])
    mb.box(((vx0 + vx1) / 2 - 0.01, (vy0 + vy1) / 2, h - 0.02), (vx1 - vx0 + 0.03, vy1 - vy0 + 0.04, 0.04), 0, M["汉白玉"])
    for y in (vy0 + 0.225, vy1 - 0.225):
        mb.box((vx0 - 0.004, y, Z0 + 0.45), (0.008, 0.4, 0.44), 0, M["枣红"])
        mb.box((vx0 - 0.012, y, Z0 + 0.58), (0.012, 0.08, 0.015), 0, M["铜"])
    # 龙头（东墙出水）
    mb.seg((20.38, 1.4, h + 0.3), (20.2, 1.4, h + 0.3), 0.025, 0.025, M["铜"])
    mb.seg((20.2, 1.4, h + 0.3), (20.2, 1.4, h + 0.22), 0.02, 0.02, M["铜"])
    # 圆镜（月亮镜）
    mb.cyl((20.38, 1.4, h + 0.75), 0.33, 0.025, M["朱红"], 40, rot=Matrix.Rotation(math.radians(-90), 4, "Y"))
    mb.cyl((20.355, 1.4, h + 0.75), 0.30, 0.008, M["金"], 40, rot=Matrix.Rotation(math.radians(-90), 4, "Y"))
    mb.cyl((20.347, 1.4, h + 0.75), 0.28, 0.006, M["镜"], 40, rot=Matrix.Rotation(math.radians(-90), 4, "Y"))
    # 毛巾杆 + 毛巾
    mb.seg((20.36, 2.15, Z0 + 1.15), (20.36, 2.65, Z0 + 1.15), 0.02, 0.02, M["铜"])
    for y in (2.15, 2.65):
        mb.seg((20.38, y, Z0 + 1.15), (20.34, y, Z0 + 1.15), 0.02, 0.02, M["铜"])
    mb.box((20.33, 2.4, Z0 + 0.95), (0.03, 0.42, 0.42), 0, M["被"])
    mb.box((20.31, 2.4, Z0 + 1.16), (0.06, 0.44, 0.03), 0, M["被"])
    # 踏脚凳
    mb.box((19.62, 1.4, Z0 + 0.2), (0.3, 0.4, 0.04), 0, M["朱红"])
    for dy in (-0.17, 0.17):
        mb.box((19.62, 1.4 + dy, Z0 + 0.09), (0.28, 0.03, 0.18), 0, M["朱红"])
    # 吸顶灯
    mb.cyl((18.25, 1.85, ZC - 0.06), 0.22, 0.06, M["灯罩暖"], 32)
    mb.cyl((18.25, 1.85, ZC - 0.012), 0.25, 0.012, M["金"], 32)
    # 浴室地垫（朱红）
    mb.box((17.25, 1.75, Z0 + 0.006), (0.5, 0.8, 0.012), 0, M["枕"])
    mb.obj("KID_卫_洁具家具", room=BATH, collide=True, label_zh="孩子卫生间")
    # 青花瓷圆盆
    bowl = kit.lathe([(0, 0), (0.07, 0), (0.08, 0.01), (0.2, 0.1), (0.21, 0.14), (0.195, 0.145), (0.185, 0.11),
                      (0.06, 0.035), (0, 0.035)], 40, (20.12, 1.4, Z0 + 0.72), mat=M["瓷白"], name="KID_卫_青花圆盆")
    band = kit.lathe([(0.201, 0.105), (0.211, 0.135), (0.213, 0.138), (0.203, 0.108)], 40, (20.12, 1.4, Z0 + 0.72),
                     mat=M["钴蓝"], name="KID_卫_青花圆盆_蓝边")
    kit.tag(bowl, room=BATH, label_zh="圆形洗手盆（青花瓷）", clickable=True)
    kit.tag(band, room=BATH, role="trim")
    # 马桶（程序做，白瓷）
    t = MB()
    tx, ty = 20.05, 2.95
    t.cyl((tx, ty, Z0), 0.13, 0.25, M["瓷白"], 24, r2=0.11)
    bowl2 = kit.lathe([(0.0, 0.0), (0.12, 0.0), (0.2, 0.12), (0.21, 0.14), (0.19, 0.15), (0.17, 0.12), (0.0, 0.05)], 32,
                      (tx - 0.1, ty, Z0 + 0.25), mat=M["瓷白"], name="KID_卫_马桶_盆")
    bowl2.scale = (1.3, 1.0, 1.0)
    seat = kit.lathe([(0.17, 0.0), (0.215, 0.0), (0.22, 0.02), (0.17, 0.025)], 32, (tx - 0.1, ty, Z0 + 0.4),
                     mat=M["瓷白"], name="KID_卫_马桶_圈")
    seat.scale = (1.3, 1.0, 1.0)
    t.box((20.27, ty, Z0 + 0.62), (0.2, 0.44, 0.42), 0, M["瓷白"])
    t.box((20.27, ty, Z0 + 0.845), (0.22, 0.46, 0.03), 0, M["瓷白"])
    t.cyl((20.2, ty + 0.12, Z0 + 0.86), 0.02, 0.012, M["铜"], 12)
    to = t.obj("KID_卫_马桶", room=BATH, label_zh="马桶", collide=True)
    for o in (bowl2, seat):
        kit.tag(o, room=BATH)
    kit.bevel(to, 0.01, 2)
    kit.light("point", (18.25, 1.85, ZC - 0.25), 40, 3000, size=0.12, name="KID_卫_吸顶光", room=BATH)


# =========================================================================== 8. 藏宝阁塔 + 小旋梯 + 秘密基地
def tower_room(P):
    """藏宝阁：一圈博古架（bogu_all 里做）、中间茶桌绣墩、宝箱、青花大瓶、宫灯吊灯；小旋梯上塔尖秘密基地。"""
    cx, cy = 23.35, 0.55
    place("cn_tea_table", (cx, cy, Z0), 0, 1.0, name="KID_塔_茶桌", room=TOWER, label_zh="赏宝小桌", collide=True)
    for a in (200, 20):
        x = cx + 0.75 * math.cos(math.radians(a))
        y = cy + 0.75 * math.sin(math.radians(a))
        drum_stool((x, y, Z0), a + 90, 0.95, name="KID_塔_绣墩", room=TOWER)
    put_treasure(P, "铜鼎", (cx - 0.1, cy, Z0 + 0.5), 0, 1.0)
    put_treasure(P, "漆盒", (cx + 0.18, cy + 0.1, Z0 + 0.5), 30, 1.0)
    # 宝箱（朱漆描金）
    mb = MB()
    bx, by = 22.0, -0.3
    mb.box((bx, by, Z0 + 0.22), (0.8, 0.48, 0.44), 30, M["朱红"])
    mb.cyl((bx, by, Z0 + 0.44), 0.24, 0.8, M["朱红"], 16, rot=Matrix.Rotation(math.radians(30), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y") @ Matrix.Translation((0, 0, -0.4)))
    for s in (-0.3, 0.0, 0.3):
        c = Vector((bx, by)) + Vector((math.cos(math.radians(30)), math.sin(math.radians(30)))) * s
        mb.box((c.x, c.y, Z0 + 0.22), (0.04, 0.5, 0.45), 30, M["金"])
    c = Vector((bx, by)) + Vector((math.sin(math.radians(30)), -math.cos(math.radians(30)))) * 0.245
    mb.box((c.x, c.y, Z0 + 0.4), (0.1, 0.02, 0.12), 30, M["金"])
    mb.obj("KID_塔_宝箱", room=TOWER, label_zh="宝箱", clickable=True, collide=True)
    # 青花大瓶（暗门旁）
    put_treasure(P, "青花瓶", (21.2, 2.75, Z0), 0, 2.6)
    # 宫灯（大号）
    place("cn_lantern", (cx, cy, ZC - 0.32 - 0.9), 0, 1.5, name="KID_塔_宫灯", room=TOWER, role="light",
              label_zh="宫灯", float_ok=True)
    rod = kit.cylinder(0.01, 0.32, (cx, cy, ZC - 0.32), mat=M["金"], name="KID_塔_吊杆", segments=8)
    kit.tag(rod, role="hanging", room=TOWER)
    # v4c：藏宝阁宫灯原来 40 W 在灯笼里；挪到灯笼底（ZC − 1.22）下面，50 W、2800 K
    put_light("KID_塔_宫灯光", (cx, cy, ZC - 1.30), 50, 2800, 0.08, TOWER, old=(40, (cx, cy, ZC - 0.7), 2700))


def tower_window_guards():
    """v6：六扇塔窗里侧各一道窗栏，顶离窗台 0.72，竖杆净缝 ≤0.07，中间没有横条。"""
    faces, _ = room_faces(TOWER)
    mb = MB()
    for f in faces:
        for o in f["ops"]:
            if o["kind"] != "window":
                continue
            a, d, n = f["a"], f["d"], f["n"]
            s0, s1, z0 = o["s"] - o["w"] / 2 - 0.03, o["s"] + o["w"] / 2 + 0.03, o["z0"]

            def P(s, z):
                q = a + d * s + n * 0.035
                return (q.x, q.y, z)
            for z in (z0 - 0.02, z0 + 0.72):
                mb.seg(P(s0, z), P(s1, z), 0.035, 0.035, M["朱红"])
            cnt = int(math.ceil((s1 - s0) / 0.082))
            for i in range(cnt + 1):
                s = s0 + (s1 - s0) * i / cnt
                thick = 0.03 if i in (0, cnt) else 0.014
                mb.cyl(P(s, z0 - 0.02), thick / 2, 0.74, M["朱红" if i in (0, cnt) else "金"], 6)
            for s in (s0, s1):
                mb.sphere(P(s, z0 + 0.76), 0.028, M["金"], 10, 6)
    mb.obj("KID_塔_窗栏", room=TOWER, collide=True, label_zh="塔窗护栏")


def spiral_stair():
    """小旋梯：圆心 (25.056,-1.580)，外半径 0.8，20 级（踏高 0.2115），每级转 22.5°，逆时针上；
    朱红中柱、深色木扇形踏板、外圈金扶手（高 1.10）+ 竖棂（每级 3 根，净缝 ≤0.09）。"""
    n = 20
    rise = (ZB - Z0) / n
    a0 = 120.0
    step = 22.5
    # 踏板原型（原点在旋梯圆心）
    mb = MB()
    k = 6
    ri, ro = 0.05, SR
    span = step + 2.0
    pts_o = [(ro * math.cos(math.radians(-span / 2 + span * i / k)), ro * math.sin(math.radians(-span / 2 + span * i / k))) for i in range(k + 1)]
    pts_i = [(ri * math.cos(math.radians(span / 2 - span * i / k)), ri * math.sin(math.radians(span / 2 - span * i / k))) for i in range(k + 1)]
    poly = pts_o + pts_i
    tread = kit.extrude_polygon(poly, -0.045, 0.0, M["木"], "KID_旋梯_踏板")
    me = tread.data
    for v in me.vertices:
        v.co += tread.location
    tread.location = (0, 0, 0)
    nose = MB()
    for i in range(k):
        p0 = pts_o[i]
        p1 = pts_o[i + 1]
    tread_objs = []
    for i in range(n - 1):
        z = Z0 + (i + 1) * rise
        ang = a0 + i * step
        o = tread if i == 0 else kit.dup(tread, name="KID_旋梯_踏板")
        o.location = (SC.x, SC.y, z)
        o.rotation_euler = (0, 0, math.radians(ang))
        kit.tag(o, room=TOWER, collide=True, float_ok=True)     # 悬挑踏板：插在中柱上，不落地
        tread_objs.append(o)
    # 中柱
    col = MB()
    col.cyl((SC.x, SC.y, Z0), 0.09, 0.05, M["金"], 16)
    col.cyl((SC.x, SC.y, Z0), 0.065, ZB + 1.0 - Z0, M["朱红"], 16)
    col.sphere((SC.x, SC.y, ZB + 1.03), 0.07, M["金"], 12, 8)
    col.obj("KID_旋梯_中柱", room=TOWER, collide=True)
    # 扶手螺旋 + 竖棂
    rr = SR - 0.04
    path = []
    total = (n - 1) * step
    npt = 120
    for j in range(0, npt + 1):
        t = j / float(npt)
        ang = math.radians(a0 - step / 2 + total * t + step * 0.3)
        z = Z0 + rise * (1.3 + (n - 1) * t) + 1.075          # 和踏步同坡，扶手顶离每级踏面 ≥1.10
        path.append((SC.x + rr * math.cos(ang), SC.y + rr * math.sin(ang), z))
    prof = [(0.025 * math.cos(2 * math.pi * i / 8), 0.025 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
    hr = kit.sweep(path, prof, mat=M["金"], name="KID_旋梯_扶手")
    kit.tag(hr, room=TOWER, float_ok=True)                     # 扶手架在竖棂上
    bal = kit.cylinder(0.008, 1.0, (0, 0, 0), mat=M["朱红"], name="KID_旋梯_竖棂", segments=sg(8))
    first = True
    for i in range(n - 1):
        z = Z0 + (i + 1) * rise
        for f in (-0.33, 0.0, 0.33):              # 手机档也每级 3 根，缝 ≤0.09
            ang = math.radians(a0 + i * step + f * step)
            zr = Z0 + rise * (i + f + 1.5) + 1.075
            h = zr - z
            o = bal if first else kit.dup(bal, name="KID_旋梯_竖棂")
            first = False
            o.location = (SC.x + rr * math.cos(ang), SC.y + rr * math.sin(ang), z)
            o.scale = (1, 1, h)
            kit.tag(o, room=TOWER)
    return a0 + (n - 1) * step


def secret_base(exit_ang):
    """塔尖秘密基地（+9.18 面层，改动 到 z 12.1）：软垫地面、懒人豆袋、望远镜、宝箱、星星吊顶和串灯、
    洞边护栏（高 1.1，出梯口留空）、一圈回纹护栏（拱窗窗台只高 0.42，防跌）。"""
    # 第三版：地面铺到塔墙内皮（检查量得内皮 r 约 3.43~3.5 = 顶点半径 3.5 的 16 边形），不露结构板；
    # 洞口这圈让给收边圈板（r 0.80~0.98，压在结构板洞边 0.08 上），旋梯外沿到洞边的 0.1 m 空隙盖住。
    holes = [[(SC.x + 0.98 * math.cos(2 * math.pi * k / 32), SC.y + 0.98 * math.sin(2 * math.pi * k / 32)) for k in range(32)]]
    r16 = 3.495
    circ = [(TC.x + r16 * math.cos(2 * math.pi * k / 16), TC.y + r16 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
    g = kit.polygon_floor(circ, ZB, 0.03, M["木"], "KID_基地_地面", holes=holes)
    kit.tag(g, role="floor", room=TOWER, collide=True, label_zh="塔尖秘密基地")
    nr = 24 if LOW else 48
    ring_o = [(SC.x + 0.98 * math.cos(2 * math.pi * k / nr), SC.y + 0.98 * math.sin(2 * math.pi * k / nr)) for k in range(nr)]
    ring_i = [(SC.x + 0.80 * math.cos(2 * math.pi * k / nr), SC.y + 0.80 * math.sin(2 * math.pi * k / nr)) for k in range(nr)]
    rp = kit.polygon_floor(ring_o, ZB, 0.03, M["朱红"], "KID_基地_洞边收边圈板", holes=[ring_i])
    kit.tag(rp, role="floor", room=TOWER, collide=True, label_zh="洞边收边圈板（盖住旋梯外沿到洞边的缝）")
    nose = kit.lathe([(0.795, -0.03), (0.812, -0.03), (0.812, 0.006), (0.795, 0.006)], sg(48), (SC.x, SC.y, ZB),
                     mat=M["金"], name="KID_基地_洞边金口")
    kit.tag(nose, role="trim", room=TOWER)
    mat_c = [(23.35 + 1.35 * math.cos(2 * math.pi * k / 40), 0.75 + 1.35 * math.sin(2 * math.pi * k / 40)) for k in range(40)]
    m2 = kit.polygon_floor(mat_c, ZB + 0.05, 0.05, M["垫"], "KID_基地_圆软垫")
    kit.bevel(m2, 0.02, 2)
    kit.tag(m2, role="floor", room=TOWER, collide=True)
    # 洞边护栏
    mb = MB()
    top = ZB + 1.1
    ring = []
    ea = exit_ang % 360
    nseg = 20 if LOW else 64
    for j in range(0, nseg + 1):
        ang = math.radians(ea + 28 + (360 - 56) * j / nseg)
        ring.append((SC.x + 0.95 * math.cos(ang), SC.y + 0.95 * math.sin(ang)))
    for (p, q) in zip(ring[:-1], ring[1:]):
        mb.seg((p[0], p[1], top - 0.03), (q[0], q[1], top - 0.03), 0.05, 0.05, M["朱红"])
        mb.seg((p[0], p[1], ZB + 0.03), (q[0], q[1], ZB + 0.03), 0.05, 0.05, M["朱红"])
    L = 0.0
    for (p, q) in zip(ring[:-1], ring[1:]):
        L += math.dist(p, q)
    acc = 0.0
    nxt = 0.0
    for (p, q) in zip(ring[:-1], ring[1:]):
        d = math.dist(p, q)
        while nxt <= acc + d:
            t = (nxt - acc) / d
            x = p[0] + (q[0] - p[0]) * t
            y = p[1] + (q[1] - p[1]) * t
            mb.box((x, y, (ZB + 0.06 + top - 0.06) / 2), (0.02, 0.02, top - ZB - 0.12), 0, M["朱红"])
            nxt += 0.25 if LOW else 0.085
        acc += d
    for p in (ring[0], ring[-1]):
        mb.cyl((p[0], p[1], ZB), 0.04, 1.15, M["朱红"], 12)
        mb.sphere((p[0], p[1], ZB + 1.17), 0.05, M["金"], 12, 8)
    # 一圈护栏（离墙约 0.2，竖棂净缝 ≤0.065）
    R = 2.92
    N = 12 if LOW else 32
    for i in range(N):
        a0 = 2 * math.pi * i / N
        a1 = 2 * math.pi * (i + 1) / N
        p0 = (TC.x + R * math.cos(a0), TC.y + R * math.sin(a0))
        p1 = (TC.x + R * math.cos(a1), TC.y + R * math.sin(a1))
        huiwen_rail(mb, p0, p1, ZB, ZB + 1.0, fret=False)
    mb.obj("KID_基地_护栏", room=TOWER, collide=True, label_zh="秘密基地护栏")
    # 豆袋
    for i, (x, y, ck) in enumerate(((23.0, 1.3, "蓝"), (23.9, 1.5, "红"), (22.6, 0.4, "橙"))):
        me = mb_mesh("KIDmb_豆袋%d" % i, [E(0, 0, 0.18, 0.36, 0.34, 0.2), E(0.05, 0.12, 0.34, 0.28, 0.2, 0.14)], 0.05)
        o = bpy.data.objects.new("KID_基地_豆袋", me)
        me.materials.append(plush_mat(ck, *PAL[ck]))
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        COLL.objects.link(o)
        decimate_to(o, 700)
        me = o.data
        xs = [v.co.x for v in me.vertices]
        zs = [v.co.z for v in me.vertices]
        for v in me.vertices:
            v.co.z -= min(zs)
        o.location = (x, y, ZB + 0.05 - 0.008)
        o.rotation_euler = (0, 0, i * 1.7)
        if LOW:
            decimate_to(o, 250)
        kit.uv_world_box(o)
        kit.tag(o, room=TOWER, label_zh="懒人豆袋", collide=True)
    # 望远镜（对着西南的拱窗看庄园）
    t = MB()
    tx, ty = 22.3, -1.55
    for k in range(3):
        a = math.radians(90 + 120 * k)
        t.seg((tx + 0.3 * math.cos(a), ty + 0.3 * math.sin(a), ZB), (tx, ty, ZB + 1.0), 0.02, 0.02, M["木"])
    t.cyl((tx, ty, ZB + 0.98), 0.04, 0.06, M["铜"], 12)
    dv = Vector((tx - TC.x, ty - TC.y, 0)).normalized()
    dv.z = 0.28
    dv.normalize()
    rot = Vector((0, 0, 1)).rotation_difference(dv).to_matrix().to_4x4()
    t.cyl((tx, ty, ZB + 1.05), 0.045, 0.6, M["铜"], 20, r2=0.06, rot=rot)
    rot2 = Vector((0, 0, 1)).rotation_difference(-dv).to_matrix().to_4x4()
    t.cyl((tx, ty, ZB + 1.05), 0.02, 0.22, M["黑"], 12, rot=rot2)
    t.obj("KID_基地_望远镜", room=TOWER, label_zh="望远镜（看整个庄园）", clickable=True, collide=True)
    # 星星吊顶 + 串灯
    zc = 11.95
    st = kit.polygon_floor(circ, zc + 0.03, 0.03, M["群青"], "KID_基地_星空吊顶")
    kit.tag(st, role="ceiling", room=TOWER)
    star = MB()
    rr = random.Random(9)
    for i in range(25 if LOW else 70):
        r = 2.9 * math.sqrt(rr.random())
        a = rr.uniform(0, 2 * math.pi)
        x, y = TC.x + r * math.cos(a), TC.y + r * math.sin(a)
        s = rr.uniform(0.012, 0.03)
        star.poly([(x - s, y, zc - 0.002), (x, y - s, zc - 0.002), (x + s, y, zc - 0.002), (x, y + s, zc - 0.002)][::-1], M["星"])
    nb = 12 if LOW else 36
    for i in range(nb):
        a = 2 * math.pi * i / nb
        z = 11.7 + 0.12 * math.cos(a * 4)
        star.sphere((TC.x + 2.95 * math.cos(a), TC.y + 2.95 * math.sin(a), z), 0.025, M["灯罩暖"], 8, 4)
    star.obj("KID_基地_星星和串灯", role="light", room=TOWER, label_zh="星星灯")
    kit.light("point", (23.6, 0.6, 11.3), 30, 2700, size=0.1, name="KID_基地灯光", room=TOWER)
    # 小矮桌（朱漆）+ 两个蒲团 + 小宫灯 + 一摞书
    mb = MB()
    tx2, ty2 = 24.35, -0.1
    tz = ZB + 0.05          # 放在圆软垫上
    mb.cyl((tx2, ty2, tz + 0.3), 0.42, 0.035, M["朱红"], 32)
    mb.cyl((tx2, ty2, tz + 0.29), 0.425, 0.012, M["金"], 32)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        mb.box((tx2 + 0.3 * math.cos(a), ty2 + 0.3 * math.sin(a), tz + 0.15), (0.05, 0.05, 0.3), 0, M["朱红"])
    books(mb, tx2 - 0.2, ty2 - 0.05, tz + 0.342, 0.22, (1, 0), (0, 1), 0.06, 41)
    mb.obj("KID_基地_小矮桌", room=TOWER, collide=True, label_zh="秘密基地小矮桌")
    for (x, y) in ((24.0, -0.9), (25.1, 0.2)):
        c = kit.lathe([(0, 0), (0.2, 0), (0.24, 0.04), (0.23, 0.1), (0.18, 0.13), (0, 0.135)], 36, (x, y, ZB),
                      mat=M["枕"], name="KID_基地_蒲团")
        kit.tag(c, room=TOWER)
    place("cn_lantern", (tx2 + 0.15, ty2 + 0.1, tz + 0.342), 0, 0.6, name="KID_基地_小宫灯", room=TOWER, role="light",
          label_zh="小宫灯")
    # 小宝箱和小旗
    mb = MB()
    mb.box((25.3, 1.2, ZB + 0.15), (0.5, 0.32, 0.3), -30, M["朱红"])
    mb.box((25.3, 1.2, ZB + 0.31), (0.52, 0.34, 0.03), -30, M["金"])
    mb.cyl((24.9, 2.0, ZB), 0.012, 1.3, M["木"], 8)
    mb.poly([(24.9, 2.0, ZB + 1.3), (24.9, 2.0, ZB + 1.05), (25.3, 2.0, ZB + 1.17)], M["枕"])
    mb.poly([(25.3, 2.0, ZB + 1.17), (24.9, 2.0, ZB + 1.05), (24.9, 2.0, ZB + 1.3)], M["枕"])
    mb.obj("KID_基地_宝箱和小旗", room=TOWER, collide=True)


# =========================================================================== 主流程
def build(coll, args):
    global COLL
    COLL = coll
    _LOWMESH.clear()
    _DRUM.clear()
    V4C.clear()
    _SWAP.clear()
    build_mats()
    finishes()
    columns()
    tower_window_guards()
    caisson()
    loft_bed()
    P = treasure_protos()
    bogu_all(P)
    zodiac_clock()
    mural_and_wall()
    center_set()
    bathroom()
    tower_room(P)
    exit_ang = spiral_stair()
    secret_base(exit_ang)
    seat = plush_sofa()
    KID_v5.extras()      # v5：长卷墙、蟠龙柱、天花支条、月洞门帘、书桌和生活痕迹、更多玩偶和细毛
    kit.tag_all(coll, level="F2")
    for o in coll.all_objects:        # v4c：网页灯都标要烘（烘进光照图，烘过的房间关掉实时灯）
        if o.type == "LIGHT":
            kit.tag(o, x_bake=True, x_bake_note="网页烘进光照图；烘过的房间关掉这盏实时灯")
    return seat


def my_zone_check(coll):
    """改动：塔区上限放到 12.1 后再查一遍越界（kit.zone_check 只认总图 9.15）。"""
    zones = [dict(z) for z in plan.zones(CODE)]
    for z in zones:
        if plan.point_in_polygon((TC.x, TC.y), z["polygon"]):
            z["z"] = [z["z"][0], ZB_TOP]
    bad = []
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in coll.all_objects:
        if kit.is_preview(o) or o.type not in ("MESH", "LIGHT", "EMPTY"):
            continue
        if o.type == "MESH":       # 按网格顶点查（弧形塔里包围盒角点必然出圆，不准）
            me = o.evaluated_get(dg).to_mesh()
            mw = o.matrix_world
            pts = [mw @ v.co for v in me.vertices]
            o.evaluated_get(dg).to_mesh_clear()
        else:
            pts = [o.matrix_world.translation]
        out = 0
        for p in pts:
            if not any(z["z"][0] - 0.05 <= p.z <= z["z"][1] + 0.05 and plan.point_in_polygon((p.x, p.y), z["polygon"], 0.05)
                       for z in zones):
                out += 1
        if out:
            bad.append(dict(name=o.name, verts_out=out, of=len(pts)))
    return bad


def _world_tree(objs):
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in objs:
        if o is None or o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = o.matrix_world
        off = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        polys += [[off + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def door_scan():
    """暗门 10°~80° 每 5° 转一档，数门扇（连门上宝贝）和两侧固定博古架（连架上宝贝）的三角面相交对数。"""
    door = bpy.data.objects.get("KID_博古架_暗门")
    if door is None:
        return {"error": "没找到暗门"}
    dset = [door] + list(door.children)
    fixed = [o for o in COLL.all_objects if o.type == "MESH" and o not in dset and (
        o.name.startswith("KID_博古架_0") or o.name.startswith("KID_博古架_2") or
        (o.name.startswith("KID_宝贝_") and o.parent is None and 20.4 < o.matrix_world.translation.x < 23.7
         and o.matrix_world.translation.y < 4.1))]
    rz0 = door.rotation_euler.z
    rows = []
    for deg in range(10, 81, 5):
        door.rotation_euler.z = rz0 + math.radians(deg)
        n = len(_world_tree(dset).overlap(_world_tree(fixed)))
        bpy.context.view_layer.update()
        xs = [(door.matrix_world @ Vector(c)).x for c in door.bound_box]
        rows.append({"度": deg, "相交对数": n, "门扇x范围": [round(min(xs), 3), round(max(xs), 3)]})
    door.rotation_euler.z = rz0
    bpy.context.view_layer.update()
    hinge = door.matrix_world.translation
    return {"铰链": [round(hinge.x, 3), round(hinge.y, 3), round(hinge.z, 3)], "固定件数": len(fixed),
            "门上件数": len(dset), "逐档": rows, "最大相交对数": max(r["相交对数"] for r in rows)}


def _runs(flags, step):
    """布尔序列里连续 False（没挡住）的最长段长度。"""
    best = cur = 0
    for f in flags:
        cur = 0 if f else cur + 1
        best = max(best, cur)
    return round(best * step, 3)


def measure_gaps():
    """自量缝（都打射线，只看本块几何）：楼阁东边护栏、台阶临空侧竖棂、秘密基地洞口护笼；台阶踏步高宽。"""
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()

    def hit(o, dvec, dist=3.0):
        h, loc, nrm, idx, ob, _ = sc.ray_cast(dg, Vector(o), Vector(dvec), distance=dist)
        return loc if h else None
    out = {}
    st = 0.002
    # 1) 楼阁东边护栏（平面 x 18.62）：从房间里往西打，挡在 x ≥ 18.58 就算栏杆挡住
    ys = [4.56 + st * i for i in range(int((9.24 - 4.56) / st))]
    seg = {}
    for z in (7.15, 7.30, 7.45, 7.60, 7.72):
        fl_a, fl_b, ent = [], [], []
        for y in ys:
            p = hit((19.0, y, z), (-1, 0, 0), 1.0)
            blk = p is not None and p.x >= 18.58
            if y < 6.33:
                fl_a.append(blk)
            elif y > 6.97:
                fl_b.append(blk)
            else:
                ent.append(blk)
        seg["z%.2f" % z] = {"南段 y4.56~6.33 最大缝": _runs(fl_a, st), "北段 y6.97~9.24 最大缝": _runs(fl_b, st),
                            "台阶入口最大空": _runs(ent, st)}
    out["楼阁东边护栏"] = seg
    # 2) 台阶临空侧竖棂（平面 x 19.60）：踏面上方 0.15/0.45/0.75 处从东往西打
    def tread_top(y):
        k = min(9, max(1, int((y - 4.50) / 0.25) + 1))
        return Z0 + k * 0.21
    ys2 = [4.62 + st * i for i in range(int((6.64 - 4.62) / st))]
    seg2 = {}
    for h in (0.15, 0.45, 0.75):
        fl = []
        for y in ys2:
            p = hit((19.9, y, tread_top(y) + h), (-1, 0, 0), 1.0)
            fl.append(p is not None and p.x >= 19.36)
        seg2["踏面上 %.2f" % h] = _runs(fl, st)
    out["台阶竖棂最大缝"] = seg2
    # 3) 秘密基地洞口护笼（以旋梯圆心 r 0.95）：从里往外每 0.1° 打一条，出梯口 ±28° 除外
    door = bpy.data.objects.get("KID_旋梯_中柱")
    ea = (120.0 + 19 * 22.5) % 360
    seg3 = {}
    for zz in (0.3, 0.6, 0.9):
        fl = []
        for k in range(3600):
            a = k * 0.1
            da = (a - ea + 180) % 360 - 180
            if abs(da) <= 30:
                continue
            ar = math.radians(a)
            dv = Vector((math.cos(ar), math.sin(ar), 0))
            o = Vector((SC.x + 0.5 * dv.x, SC.y + 0.5 * dv.y, ZB + zz))
            r = 9
            for _ in range(4):                      # 碰到里圈的旋梯扶手就穿过去接着打，只认护笼
                p = hit(o, dv, 0.6)
                if p is None:
                    break
                r = (Vector((p.x, p.y)) - SC).length
                if r >= 0.92:
                    break
                o = p + dv * 0.005
            fl.append(0.92 <= r <= 0.99)
        seg3["基地面上 %.1f" % zz] = round(_runs(fl, 1.0) * math.radians(0.1) * 0.95, 3)
    out["洞口护笼最大缝"] = seg3
    # 4) 台阶踏步：在 x 18.85（避开铜拉手）往下打。踏高 = 相邻两级踏面中线高差；踏宽 = 相邻两级踢面（抽屉面）前沿的间距
    tops = []
    for i in range(1, 10):
        p = hit((18.85, 4.50 + (i - 0.5) * 0.25, Z0 + 3.0), (0, 0, -1), 4.0)
        tops.append(round(p.z, 4) if p is not None else None)
    fronts = []
    for i in range(2, 10):
        y = 4.50 + (i - 1.5) * 0.25
        while y < 4.50 + (i - 0.5) * 0.25:
            p = hit((18.85, y, Z0 + 3.0), (0, 0, -1), 4.0)
            if p is not None and tops[i - 2] is not None and p.z > tops[i - 2] + 0.1:
                fronts.append(round(y, 3))
                break
            y += 0.001
    out["抽屉台阶"] = {"各级踏面高（离地）": [round(t - Z0, 3) for t in tops if t is not None],
                     "踏高": [round(b - a, 3) for a, b in zip(tops[:-1], tops[1:]) if a and b],
                     "踏宽": [round(b - a, 3) for a, b in zip(fronts[:-1], fronts[1:])],
                     "第一级高（离地）": round(tops[0] - Z0, 3) if tops[0] else None}
    out["小旋梯"] = {"踏高": round((ZB - Z0) / 20, 4), "每级转角": 22.5, "外沿": SR,
                    "行走线 r0.5 处踏宽": round(0.5 * math.radians(22.5), 3)}
    return out


def window_scan(coll):
    """（第四版）：这一块的窗逐个量。窗洞按总图 openings（SHELL_B 照它装框）。判法照合装 查低窗.py：
    窗前 = 沿墙窗宽两边各放 0.2、墙内皮往屋里 0.6；能踩的件 = 底 ≤ 楼面 + 0.35、在窗前范围里的顶点最高处 > 楼面 + 0.3；
    去掉地面、墙饰面、灯、帘、护栏这类不能踩的（同一张排除表）。合装用包围盒，这里用世界顶点。
    每扇窗另报「窗前 3 m 内最近的能踩件」离墙内皮多远。塔尖秘密基地的拱窗归 SHELL_A、不在总图 openings 里，
    按整圈塔墙内皮（r 3.43）往里 0.6 m 量。"""
    import re
    skip = re.compile("地面|墙|吊顶|踢脚|饰面|顶棚|窗帘|纱|帘|幔|灯|lamp|Lamp|light|画|相框|镜|门|插座|开关|地毯|rug|毯垫|"
                      "砖缝|拼花|框条|线脚|护墙|窗台|窗套|窗框|限位|护栏|栏杆|扶手|暖气片罩")
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    vs_all = []
    for o in coll.all_objects:
        if o.type != "MESH" or kit.is_preview(o) or skip.search(o.name + " " + o.data.name):
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = o.matrix_world
        pts = [mw @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        if pts:
            vs_all.append((o.name, pts, min(p.z for p in pts)))
    res = []
    for rid in (ROOM, BATH, TOWER):
        poly = plan.room(rid)["polygon"]
        for op in plan.openings(room_id=rid):
            if op.get("kind") != "window":
                continue
            w = plan.wall(op["wall"])
            q0, q1 = Vector((w["p0"][0], w["p0"][1], 0)), Vector((w["p1"][0], w["p1"][1], 0))
            d = (q1 - q0).normalized()
            c = q0 + d * float(op["center_offset"])
            n = Vector((-d.y, d.x, 0))
            th = float(w.get("thickness", 0.3))
            if not plan.point_in_polygon((c.x + n.x * (th / 2 + 0.3), c.y + n.y * (th / 2 + 0.3)), poly):
                n = -n
            hw = float(op["width"]) / 2 + 0.2
            sill = float(op.get("sill") or 0.0)
            near, inside = None, []
            for name, pts, zmin in vs_all:
                if zmin > Z0 + 0.35:
                    continue
                uv = [((p - c).dot(n) - th / 2, p.z) for p in pts if abs((p - c).dot(d)) <= hw and p.z < Z0 + 4.5]
                fr = [(v, z) for v, z in uv if -0.05 <= v <= 3.0 and z > Z0 + 0.3]
                if not fr:
                    continue
                dist = max(0.0, min(v for v, z in fr))
                top = max(z for v, z in uv if -0.05 <= v <= 0.6) - Z0 if any(-0.05 <= v <= 0.6 for v, z in uv) else 0.0
                if near is None or dist < near[0]:
                    near = (round(dist, 3), name, round(max(z for v, z in fr) - Z0, 3))
                if dist <= 0.6 and top > 0.3:
                    inside.append(dict(件=name, 离墙内皮=round(dist, 3), 高=round(top, 3)))
            res.append(dict(窗=op["id"], 间=rid, 窗台=sill, 窗宽=float(op["width"]),
                            窗中=[round(c.x, 3), round(c.y, 3)], 归低窗=sill < 0.9,
                            窗前06内能踩件=inside,
                            最近能踩件=dict(离墙内皮=near[0], 件=near[1], 高=near[2]) if near else None))
    # 塔尖秘密基地：整圈塔墙内皮 0.6 m 内
    r_in = 3.43
    near, inside = None, []
    for name, pts, zmin in vs_all:
        if zmin < ZB - 0.1 or zmin > ZB + 0.35:
            continue
        rz = [((Vector((p.x, p.y)) - Vector((TC.x, TC.y))).length, p.z) for p in pts if ZB + 0.3 < p.z < ZB + 3.0]
        if not rz:
            continue
        rmax = max(r for r, z in rz)
        dist = max(0.0, r_in - rmax)
        if near is None or dist < near[0]:
            near = (round(dist, 3), name, round(max(z for r, z in rz) - ZB, 3))
        if dist <= 0.6:
            inside.append(dict(件=name, 离墙内皮=round(dist, 3), 高=round(max(z for r, z in rz) - ZB, 3)))
    res.append(dict(窗="塔尖拱窗（SHELL_A，整圈）", 间=TOWER, 窗台=round(9.6 - ZB, 3), 归低窗=True,
                    窗前06内能踩件=inside, 最近能踩件=dict(离墙内皮=near[0], 件=near[1], 高=near[2]) if near else None,
                    说明="基地地面 %.2f；护栏 r 2.92（顶离地面 1.0）挡在窗前，不算能踩" % ZB))
    return res


def tri_report(coll, top=40):
    """三角形分项（含实例，按名字前缀合并）。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    agg = {}
    for o in coll.all_objects:
        if o.type != "MESH" or kit.is_preview(o):
            continue
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        o.evaluated_get(dg).to_mesh_clear()
        key = o.name.split(".")[0]
        a = agg.setdefault(key, [0, 0])
        a[0] += n
        a[1] += 1
    rows = sorted(agg.items(), key=lambda kv: -kv[1][0])
    print("三角形分项（前 %d）：" % top)
    for k, (n, c) in rows[:top]:
        print("  %-28s %7d  ×%d" % (k, n, c))
    return {k: v[0] for k, v in rows}


def mobile(coll, path):
    """手机版：去掉倒角修改器，每个独立网格按约 29% 减面（小网格不动），导出 KID-手机.glb。"""
    for o in coll.all_objects:
        if o.type == "MESH":
            for md in list(o.modifiers):
                if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                    o.modifiers.remove(md)
    users = {}
    for o in coll.all_objects:
        if o.type == "MESH" and not kit.is_preview(o):
            users.setdefault(o.data, []).append(o)
    lib = bpy.data.collections.get("_素材库")
    tmpc = bpy.data.collections.new("KID_tmp_dec")
    bpy.context.scene.collection.children.link(tmpc)
    for me, objs in users.items():
        nt = sum(len(p.vertices) - 2 for p in me.polygons)
        if nt < 300:
            continue
        t = bpy.data.objects.new("tmpdec", me)
        tmpc.objects.link(t)
        md = t.modifiers.new("dec", "DECIMATE")
        md.ratio = 0.29 if nt > 1000 else 0.5
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(t.evaluated_get(dg))
        bpy.data.objects.remove(t, do_unlink=True)
        for o in objs:
            o.data = new
    bpy.data.collections.remove(tmpc)
    st = kit.stats(coll)
    info = kit.export_glb(path, coll, root=CODE)
    return st, info


def main():
    t0 = time.time()
    args = kit.parse_args([("code", CODE)])
    kit.reset_scene()
    coll = kit.use(kit.collection(CODE))
    seat = build(coll, args)
    for o in coll.all_objects:
        if "x_used" in o.keys():
            del o["x_used"]
    no_render = getattr(args, "no_render", False)
    args.no_render = True
    st = kit.finish(CODE, coll, args, ground_z=Z0)
    out_dir = getattr(args, "out", None) or os.path.join(ROOT, "blender", "out")
    qa_dir = os.path.join(ROOT, "qa", "modules", CODE)
    bad = my_zone_check(coll)
    st["tri_breakdown"] = tri_report(coll)
    st["暗门扫转"] = door_scan()
    st["缝量测"] = measure_gaps()
    print("暗门扫转：", json.dumps(st["暗门扫转"], ensure_ascii=False))
    print("缝量测：", json.dumps(st["缝量测"], ensure_ascii=False))
    st["低窗前量测"] = window_scan(coll)
    print("低窗前量测：", json.dumps(st["低窗前量测"], ensure_ascii=False))
    # 检查图：外壳预览（墙、窗、楼板、天空）里出；月洞门外补东走廊
    renders = []
    if not no_render:
        kit.room_preview([ROOM, BATH, TOWER, "F2_CORR_E"])
        pc = bpy.data.collections.get("_外壳预览")
        # 塔里的预览吊顶会挡住旋梯洞：删掉；补塔上段（9.15~12.9）墙和带洞屋面板（洞）
        for o in list(pc.objects) if pc else []:
            if o.name.startswith("预览_吊顶_" + TOWER):
                bpy.data.objects.remove(o, do_unlink=True)
        kit.use(pc)
        circ = [(TC.x + 3.8 * math.cos(2 * math.pi * k / 16), TC.y + 3.8 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
        hole = [[(SC.x + 0.9 * math.cos(2 * math.pi * k / 32), SC.y + 0.9 * math.sin(2 * math.pi * k / 32)) for k in range(32)]]
        sl = kit.extrude_polygon(circ, 8.95, 9.15, "混凝土_光面", "预览_塔屋面板", holes=hole)
        kit.tag(sl, preview=True)
        for k in range(16):
            a0 = 2 * math.pi * k / 16
            a1 = 2 * math.pi * (k + 1) / 16
            p0 = (TC.x + 3.5 * math.cos(a0), TC.y + 3.5 * math.sin(a0))
            p1 = (TC.x + 3.5 * math.cos(a1), TC.y + 3.5 * math.sin(a1))
            L = math.dist(p0, p1)
            ops = [dict(offset=L / 2, width=0.6, height=1.8, sill=0.45, shape="arch")] if k % 2 == 0 else []
            w = kit.wall(p0, p1, 9.15, 12.9, 0.6, ops, mat=("石灰岩_米白", "灰泥_白"), name="预览_塔上段墙_%d" % k,
                         extend=(0.12, 0.12))
            kit.tag(w, preview=True)
        cap = kit.extrude_polygon(circ, 12.9, 13.1, "混凝土_光面", "预览_塔顶")
        kit.tag(cap, preview=True)
        gnd = kit.box((300, 300, 0.1), (0, 20, -0.05), mat="草坪", name="预览_地面")
        kit.tag(gnd, preview=True)
        kit.use(coll)
        sc = bpy.context.scene
        sc.view_settings.exposure = 0.6
        try:      # v4c：灯多了 EEVEE 报「Shadow buffer full」（2530/2048），会少画阴影、图偏亮；阴影池加到 1024 MB
            sc.eevee.shadow_pool_size = "1024"
        except Exception as e:
            print("阴影池没改成：", e)
        views = [
            ("进门第一眼", (19.3, 10.1, 6.5), (18.5, 5.0, 6.3), 18.0),
            ("从窗边回看", (23.2, 4.4, 6.6), (17.3, 7.5, 6.8), 18.0),
            ("近景_生肖玩偶沙发", (21.55, 6.7, 6.0), (23.3, 7.25, 5.45), 20.0),
            ("近景_小楼阁床", (20.9, 8.6, 6.2), (17.6, 6.4, 6.4), 20.0),
            ("近景_楼阁上层大床_从楼梯顶看", (18.42, 6.45, 8.05), (17.3, 8.7, 7.3), 16.0),
            ("近景_房间中部圆桌", (23.0, 5.0, 6.4), (21.2, 7.9, 5.4), 22.0),
            ("近景_藻井和宫灯", (19.2, 9.6, 5.6), (20.9, 7.25, 8.6), 18.0),
            ("近景_博古架暗门和生肖钟", (20.3, 8.6, 6.3), (22.0, 3.7, 6.0), 20.0),
            ("北墙_生肖钟和壁画", (20.0, 5.2, 6.3), (20.0, 10.9, 6.9), 18.0),
            ("近景_十二生肖钟", (20.6, 9.3, 6.7), (17.35, 10.88, 7.4), 24.0),
            ("卫生间", (16.6, 3.1, 6.4), (20.0, 1.0, 5.6), 16.0),
            ("藏宝阁", (21.2, 2.8, 6.4), (25.5, -1.5, 6.4), 16.0),
            ("塔尖秘密基地", (25.8, 1.4, 10.6), (22.5, -1.0, 9.8), 16.0),
        ]
        if getattr(args, "quick", False):
            views = views[:2]
        only = [s for s in os.environ.get("KID_VIEWS", "").split(",") if s]   # 第四版：只重出看得见沙发的几张
        if only:
            views = [v for v in views if v[0] in only]
        for nm, loc, tgt, lens in views:
            renders.append(kit.qa_render(os.path.join(qa_dir, nm + ".png"), loc, tgt, lens, world="day",
                                         samples=16 if getattr(args, "quick", False) else 48))
        if os.environ.get("KID_C12AB"):      # v4c：C12、C12B 机位（总图 cameras）改前改后，曝光 0.6，算整张平均亮度
            ab = {}
            for nm, loc, tgt, lens in (("C12", (19.3, 10.1, 6.5), (18.5, 5.0, 6.3), 18.0),
                                       ("C12B", (23.2, 4.4, 6.6), (17.3, 7.5, 6.8), 18.0)):
                for tg, before in (("改前", True), ("改后", False)):
                    swap_lights(before)
                    pth = os.path.join(qa_dir, "%s_%s_v4c.png" % (nm, tg))
                    renders.append(kit.qa_render(pth, loc, tgt, lens, world="day", samples=48))
                    swap_lights(False)
                    ab["%s_%s" % (nm, tg)] = mean_luma(pth)
            st["C12亮度_曝光0.6"] = ab
            print("C12 亮度：", json.dumps(ab, ensure_ascii=False))
        bg = bpy.data.objects.get("KID_藏宝阁博古架_3_0")      # v4b：近看一段藏宝阁博古架顶的防倾倒固定件
        if bg is not None and (not only or "近景_藏宝阁博古架顶防倾倒" in only):
            bpy.context.view_layer.update()
            cs = [bg.matrix_world @ Vector(c) for c in bg.bound_box]
            ctr = sum(cs, Vector()) / 8
            tgt = Vector((ctr.x, ctr.y, max(c.z for c in cs) - 0.15))
            away = Vector((TC.x - ctr.x, TC.y - ctr.y, 0)).normalized()
            cam = Vector((TC.x, TC.y, Z0 + 1.7)) + away * 0.5
            renders.append(kit.qa_render(os.path.join(qa_dir, "近景_藏宝阁博古架顶防倾倒.png"), tuple(cam), tuple(tgt),
                                         30.0, world="day", samples=48))
        door = bpy.data.objects.get("KID_博古架_暗门")
        if door is not None and not getattr(args, "quick", False) and not only:
            rz0 = door.rotation_euler.z
            door.rotation_euler.z = rz0 + math.radians(80)
            renders.append(kit.qa_render(os.path.join(qa_dir, "近景_暗门打开80度.png"), (20.9, 6.3, 6.3), (22.3, 3.9, 6.0),
                                         18.0, world="day", samples=48))
            door.rotation_euler.z = rz0
            bpy.context.view_layer.update()
        if not getattr(args, "quick", False) and not only:
            sc.view_settings.exposure = 2.0
            renders.append(kit.qa_render(os.path.join(qa_dir, "夜景_进门.png"), (19.3, 10.1, 6.5), (18.5, 5.0, 6.3), 18.0,
                                         world="night", samples=48))
            sc.view_settings.exposure = 0.6
        kit.clear_preview()
    st["renders"] = renders
    # 手机版：低细节重建一遍再导出（不存 blend、不出图）
    if not getattr(args, "no_export", False):
        global LOW
        LOW = True
        kit.reset_scene()
        coll_m = kit.use(kit.collection(CODE))
        build(coll_m, args)
        for o in coll_m.all_objects:
            if "x_used" in o.keys():
                del o["x_used"]
        kit.tag_all(coll_m, module=CODE)
        stm = kit.stats(coll_m)
        infom = kit.export_glb(os.path.join(out_dir, CODE + "-手机.glb"), coll_m, root=CODE)
        st["tris_mobile"] = stm["tris_total"]
        st["tris_mobile_unique"] = stm["tris_unique"]
        st["glb_mobile"] = infom
        st["tri_breakdown_mobile"] = tri_report(coll_m, 15)
    st["zone_check_E17"] = dict(rule="改动：T_SE 内腔 z 上限 12.1", outside=bad)
    st["plush_seat_height"] = seat
    st["time_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, CODE + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    print("KID 完成：三角 %d（去重 %d），手机 %s；kit 越界 %d，越界 %d；悬空 %d；替身 %d；座面 %s；用时 %.0f s" % (
        st["tris_total"], st["tris_unique"], st.get("tris_mobile"), len(st["zone_check"].get("outside", [])), len(bad),
        len(st["floating"]), len(st["placeholders"]), seat, time.time() - t0))
    if bad:
        print("E17 越界：", [b["name"] for b in bad][:30])
    if st["floating"]:
        print("悬空：", st["floating"][:30])


# v5：新东西放在 KID_v5.py；下面几样换成第 5 版做法（节点名不变）
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import KID_v5      # noqa: E402
KID_v5.bind(globals())
plush_sofa = KID_v5.bear_sofa
study = KID_v5.study
plush_mat = KID_v5.plush_mat
lattice_panel = KID_v5.linghua_panel
frieze_quads = KID_v5.frieze_quads


_huiwen_old = huiwen_rail


def huiwen_rail(mb, p0, p1, z0, top, **kw):
    """只有小楼阁上层换汉白玉栏板；秘密基地的护栏照旧（安全不动）。"""
    if abs(z0 - DECK_T) < 0.01:
        KID_v5.marble_rail(mb, p0, p1, z0, top)
    else:
        _huiwen_old(mb, p0, p1, z0, top, **kw)


main()

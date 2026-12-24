# -*- coding: utf-8 -*-
"""第 5 版外墙共用：城堡石墙材质（自制贴图 U 6 m × V 10 m，V=离地高）、按世界坐标铺 UV、窗下雨痕贴片。SHELL_A / SHELL_B 共用。"""
import os
import math
import bpy
import bmesh
from mathutils import Vector

ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DA = os.path.join(ROOT, "assets", "r5", "SHELL_A")
DB = os.path.join(ROOT, "assets", "r5", "SHELL_B")
WALL_NAME = "城堡石墙_米黄"
COURSE = 0.3125
LU, LV = 6.0, 10.0


def image(path, noncolor=False):
    img = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def tex_material(name, color_path, normal_path=None, rough=0.85, spec=0.35, tint=None, strength=1.0,
                 alpha=False, scale=None, emis=None, cull=False, metallic=0.0, rough_path=None):
    """glTF 认得的 Principled 材质：底色图（可乘色）+ 法线图 + 常数粗糙度；alpha=True 用图的透明通道。"""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Specular IOR Level"].default_value = spec
    vec = None
    if scale:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale[0], scale[1], 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        vec = mp.outputs["Vector"]

    def tx(p, nc=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(p, nc)
        if vec is not None:
            nt.links.new(vec, t.inputs["Vector"])
        return t
    tc_ = tx(color_path)
    out = tc_.outputs["Color"]
    if tint:
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        inp = {s.identifier: s for s in mx.inputs}
        inp["Factor_Float"].default_value = 1.0
        nt.links.new(out, inp["A_Color"])
        inp["B_Color"].default_value = (tint[0], tint[1], tint[2], 1.0)
        out = next(s for s in mx.outputs if s.identifier == "Result_Color")
    nt.links.new(out, b.inputs["Base Color"])
    if rough_path and os.path.exists(rough_path):
        tr_ = tx(rough_path, True)
        nt.links.new(tr_.outputs["Color"], b.inputs["Roughness"])
    if alpha:
        nt.links.new(tc_.outputs["Alpha"], b.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    if normal_path:
        tn = tx(normal_path, True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = strength
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if emis:
        nt.links.new(tc_.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emis
    m.use_backface_culling = cull
    return m


def wall_material(tint=None, name=WALL_NAME, d=None):
    d = d or DA
    return tex_material(name, os.path.join(d, "城堡石墙_color.jpg"), os.path.join(d, "城堡石墙_normal.jpg"),
                        rough=0.88, spec=0.3, tint=tint, strength=1.0, rough_path=os.path.join(d, "城堡石墙_rough.jpg"))


def stone_uv(obj, mat, rounds=()):
    """把 obj 上用 mat 的面按世界坐标铺 UV：u=沿面水平米数/6，v=离地高/10；高过 9.35 m 的面整皮下移到干净段。"""
    me = obj.data
    idx = {i for i, m in enumerate(me.materials) if m == mat}
    if not idx:
        return 0
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    uvl = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    M = obj.matrix_world
    NM = M.to_3x3().inverted_safe().transposed()
    n_done = 0
    for f in bm.faces:
        if f.material_index not in idx:
            continue
        n = (NM @ f.normal)
        if n.length < 1e-9:
            continue
        n.normalize()
        cos = [M @ lp.vert.co for lp in f.loops]
        zmin, zmax = min(c.z for c in cos), max(c.z for c in cos)
        shift = 0.0
        if zmax > 9.35:
            shift = math.floor((zmin - 1.6) / COURSE) * COURSE
        t = Vector((-n.y, n.x, 0.0))
        rnd, ac = None, 0.0
        fc = sum(cos, Vector()) / len(cos)
        for cx, cy, R in rounds:
            rx, ry = fc.x - cx, fc.y - cy
            d = math.hypot(rx, ry)
            if R - 0.5 <= d <= R + 0.15 and d > 1e-6 and abs(n.x * rx + n.y * ry) / d > 0.9:
                rnd, ac = (cx, cy, R), math.atan2(ry, rx)
                break
        for lp, c in zip(f.loops, cos):
            if abs(n.z) > 0.7 or t.length < 1e-6:
                lp[uvl].uv = (c.x / LU, (2.0 + (c.y % 3.0)) / LV)
                continue
            if rnd:
                cx, cy, R = rnd
                a = math.atan2(c.y - cy, c.x - cx)
                a = ac + math.remainder(a - ac, 2 * math.pi)
                u = a / (2 * math.pi) * max(1, round(2 * math.pi * R / LU))
            else:
                u = c.dot(t.normalized()) / LU
            lp[uvl].uv = (u, (c.z - shift) / LV)
        n_done += 1
    bm.to_mesh(me)
    bm.free()
    me.update()
    return n_done


def apply_stone(coll, old, rounds=()):
    """coll 里所有用 old 材质的槽换成城堡石墙，并重铺这些面的 UV。返回 (换了几个槽, 铺了几个面)。"""
    new = wall_material()
    slots = faces = 0
    done = set()
    for o in list(coll.all_objects):
        if o.type != "MESH":
            continue
        me = o.data
        for i, x in enumerate(me.materials):
            if x == old:
                me.materials[i] = new
                slots += 1
        if me.name in done or new.name not in [m.name for m in me.materials if m]:
            continue
        done.add(me.name)
        faces += stone_uv(o, new, rounds)
    return slots, faces


def plan_rounds():
    import plan
    out = []
    for t in plan.towers():
        if t.get("center"):
            out.append((t["center"][0], t["center"][1], float(t.get("outer_radius") or t["radius"])))
        for tu in t.get("turrets") or []:
            out.append((tu["center"][0], tu["center"][1], float(tu["radius"])))
    return out


def stain_material():
    return tex_material("城堡雨痕", os.path.join(DB if os.path.exists(os.path.join(DB, "雨痕.png")) else DA, "雨痕.png"),
                        rough=0.9, spec=0.2, alpha=True)


def quad(name, pts, uvs, mat, coll):
    """按四个世界坐标点建一片面（pts 逆时针朝外），uvs 对应。"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    f = bm.faces.new(vs)
    uvl = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, uvs):
        lp[uvl].uv = uv
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def pack_all():
    n = 0
    for img in bpy.data.images:
        if img.source == "FILE" and not img.packed_file and img.filepath:
            try:
                img.pack()
                n += 1
            except RuntimeError:
                pass
    return n

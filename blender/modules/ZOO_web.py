# -*- coding: utf-8 -*-
"""
ZOO_web.py —— 小动物园网页版导出（第 5 版）：打开 blender/out/ZOO.blend（高精版），在内存里换轻模、减面后导出
  ZOO.glb（桌面 ≤28 万三角）和 ZOO-手机.glb（≤6 万三角），结果补进 ZOO.stats.json。ZOO.blend 本身不改。
办法：
  - 羊驼：用不带大卷起伏的光滑底模再减面（卷毛靠法线贴图），不会像石头皮。
  - 梅花鹿：轻模展 UV，从高精版顶点色烤 512 贴图（白斑不随减面糊掉）。
  - 别的动物减面；带骨骼的把减面烘进网格。
  - 树叶片抽稀并放大；花、草、石子、落叶按比例抽；草皮毛发、粒子毛发不导出。
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/ZOO_web.py"
"""
import os
import sys
import json
import math
import re
import random
import struct
import time

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import numpy as np                     # noqa: E402
import bpy                             # noqa: E402
import bmesh                           # noqa: E402
from mathutils import Vector, kdtree   # noqa: E402
import kit                             # noqa: E402
import ZOO_animals as za               # noqa: E402
import ZOO_tex as zt                   # noqa: E402

CODE = "ZOO"
OUT = os.path.join(ROOT, "blender", "out")
za.TEX_DIR = os.path.join(OUT, "ZOO_tex")
zt.DIR = za.TEX_DIR
RNG = random.Random(7)
TRI = {"desk": {"alpaca": 3900, "deer": 3300, "rabbit": 1350, "cat": 1350, "dog": 2500, "duck": 1100, "koi": 500},
       "mobile": {"alpaca": 900, "deer": 1500, "rabbit": 950, "cat": 950, "dog": 1750, "duck": 720, "koi": 260}}
MOBILE_LIMIT = 136000
# 名字前缀 → (桌面留几成, 手机留几成)
KEEP = [("ZOO_花境", 0.3, 0.045), ("ZOO_野花", 0.2, 0.0), ("ZOO_界石", 0.1, 0.0), ("ZOO_界草", 0.14, 0.0),
        ("ZOO_界叶", 0.15, 0.0), ("ZOO_软草", 0.1, 0.0), ("ZOO_蕨丛", 0.4, 0.06), ("ZOO_落叶", 0.18, 0.0),
        ("ZOO_散干草", 0.3, 0.05), ("ZOO_门头花境", 0.8, 0.14), ("ZOO_花篮花", 1.0, 0.3), ("ZOO_沙坑石", 1.0, 0.0),
        ("ZOO_胡萝卜苗", 1.0, 0.2), ("ZOO_胡萝卜", 1.0, 1.0), ("ZOO_矮篱", 1.0, 0.6), ("ZOO_塘边石", 0.7, 0.0), ("ZOO_碎石头", 0.5, 0.0)]
KEEP_ACTIONS = {"Walking", "0|standing_0", "0|sitting_0"}
MOBILE_ONLY = "--只手机" in sys.argv            # 只重导手机档：电脑档的减面照走，不写电脑档文件
# 花草和毛这类手机档可以换简；别的件（墙板梁柱栏屋顶门）面积比电脑档少一成就换回电脑档的网格
FLORA = re.compile(r"ZOO_(花境|野花|花篮花|草花|花_|草_|软草|蕨|灌|树|网页树|叶|落叶|散干草|干草丝|界草|界叶|界石|胡萝卜|蘑菇|芦苇|睡莲|"
                   r"门头花境|草丘地道_\d+_洞口|石_|塘边石|碎石头|沙坑石|矮篱|跑道小旗)")


def tris_of(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def decimate_mesh(me, ratio, nm):
    tmp = bpy.data.objects.new("_减面临时", me)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("减面", "DECIMATE")
    md.ratio = ratio
    md.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    new.name = nm
    new.validate()
    for k in me.keys():                                  # 自定义键（zoo5_key 等）跟着走
        new[k] = me[k]
    bpy.data.objects.remove(tmp, do_unlink=True)
    return new


def apply_decimate_rigged(o, ratio):
    """带骨骼网格：单用户化，在骨骼修改器之前加减面并烘进网格（权重随顶点保留）。"""
    if o.data.users > 1:
        o.data = o.data.copy()
    md = o.modifiers.new("减面", "DECIMATE")
    md.ratio = ratio
    md.use_collapse_triangulate = True
    o.modifiers.move(len(o.modifiers) - 1, 0)
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=md.name)


def animals():
    return [o for o in bpy.data.objects if o.get("species") and o.name.startswith("ANIM_")]


def meshes_of(a):
    return [q for q in [a] + list(a.children_recursive) if q.type == "MESH"]


def unwrap(me):
    ob = bpy.data.objects.new("_展开临时", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers.active_index = 0
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob],
                                   edit_object=ob):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.008)
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.data.objects.remove(ob, do_unlink=True)


def bake_deer(web_me, hi_me, tag, size=512):
    """按高精版给轻模烤一张底色贴图，白斑按像素画（za.deer_skin）。UV 每面一小块自己铺，不靠展开算子，哪台机器结果都一样。"""
    bm = bmesh.new()
    bm.from_mesh(web_me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(web_me)
    bm.free()
    V = np.array([v.co[:] for v in web_me.vertices])
    eye = {i for i, m in enumerate(web_me.materials) if m and "动物眼" in m.name}
    while web_me.uv_layers:
        web_me.uv_layers.remove(web_me.uv_layers[0])
    web_me.uv_layers.new(name="UVMap")
    uv = web_me.uv_layers[0].data
    # 每两个三角面占一个小方格、各占一半：谁也不压谁（原来按六个朝向投影，腿和身子叠在一张图上，就是那些黑缝）
    body_f = [p for p in web_me.polygons if p.material_index not in eye]
    cols = int(math.ceil(math.sqrt((len(body_f) + 1) // 2)))
    cs = size // cols
    img = np.zeros((size, size, 3), dtype=np.float32)
    mask = np.zeros((size, size), dtype=bool)
    Q, S, YX = [], [], []
    gx, gy = np.meshgrid(np.arange(cs) + 0.5, np.arange(cs) + 0.5)
    m_ = max(1.0, cs * 0.09)
    TA = np.array(((m_, m_), (cs - 2.2 * m_, m_), (m_, cs - 2.2 * m_)))
    TB = cs - TA
    for k, p in enumerate(body_f):
        cell_i, half = divmod(k, 2)
        ox, oy = (cell_i % cols) * cs, (cell_i // cols) * cs
        T = TB if half else TA
        for j, li in enumerate(p.loop_indices):
            uv[li].uv = ((ox + T[j][0]) / size, (oy + T[j][1]) / size)
        P = np.array([V[v] for v in p.vertices])
        inside = (gx + gy > cs) if half else (gx + gy <= cs)
        ys, xs = np.nonzero(inside)
        d = (T[1][1] - T[2][1]) * (T[0][0] - T[2][0]) + (T[2][0] - T[1][0]) * (T[0][1] - T[2][1])
        a = ((T[1][1] - T[2][1]) * (gx[ys, xs] - T[2][0]) + (T[2][0] - T[1][0]) * (gy[ys, xs] - T[2][1])) / d
        b = ((T[2][1] - T[0][1]) * (gx[ys, xs] - T[2][0]) + (T[0][0] - T[2][0]) * (gy[ys, xs] - T[2][1])) / d
        pos = np.stack([a, b, 1 - a - b], 1) @ P
        # 一个像素里取 4 个小点，给白斑的边做一像素的过渡
        M_ = np.linalg.inv(np.array(((T[0][0] - T[2][0], T[1][0] - T[2][0]), (T[0][1] - T[2][1], T[1][1] - T[2][1]))))
        sub = []
        for du, dv in ((-.25, -.25), (.25, -.25), (-.25, .25), (.25, .25)):
            ab = np.stack([gx[ys, xs] + du - T[2][0], gy[ys, xs] + dv - T[2][1]], 1) @ M_.T
            sub.append(np.c_[ab, 1 - ab.sum(1)] @ P)
        Q.append(pos)
        S.append(np.stack(sub, 1))
        YX.append(np.stack([oy + ys, ox + xs], 1))
    YX = np.concatenate(YX)
    img[YX[:, 0], YX[:, 1]] = za.deer_skin(np.concatenate(Q), np.concatenate(S), *tag.split("_")[:2])
    mask[YX[:, 0], YX[:, 1]] = True
    if not mask.any():
        raise RuntimeError("鹿皮贴图一个像素都没烤到：" + tag)
    for _ in range(6):                                      # 缝外扩
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            m2 = np.roll(mask, (dy, dx), (0, 1))
            i2 = np.roll(img, (dy, dx), (0, 1))
            add = m2 & ~mask
            img[add] = i2[add]
            mask |= add
    img[~mask] = img[mask].mean(0)
    srgb = np.where(img <= 0.0031308, img * 12.92, 1.055 * np.clip(img, 0, None) ** (1 / 2.4) - 0.055)
    kit.log("鹿皮 %s：均色 %.2f %.2f %.2f" % ((tag,) + tuple(float(x) for x in srgb.reshape(-1, 3).mean(0))))
    bi = bpy.data.images.new("ZOO_鹿皮_" + tag, size, size, alpha=True)
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(srgb, 0, 1)
    bi.pixels.foreach_set(rgba.ravel())
    bi.filepath_raw = os.path.join(OUT, "ZOO_tex", "r5_deer_" + tag + ".png")
    bi.file_format = "PNG"
    bi.save()
    m = bpy.data.materials.new("ZOO_鹿皮_" + tag)
    m.use_nodes = True
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bi
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.96
    bs.inputs["Specular IOR Level"].default_value = 0.1
    import ZOO_tex as zt
    zt.add_fur_normal(m, tile=6.0, strength=0.7)      # 线上鹿身上那张细毛法线；手机档由 shrink_textures 拿掉
    ca = web_me.color_attributes.get("col")
    if ca is not None:
        web_me.color_attributes.remove(ca)
    for i, mm in enumerate(web_me.materials):
        if i not in eye:
            web_me.materials[i] = m


def swap_animals(level):
    """羊驼、鹿换成网页轻模（名字和键在根节点上，不动）。"""
    cache = {}
    for a in animals():
        sp = a.get("species")
        if sp not in ("alpaca", "deer"):
            continue
        for o in meshes_of(a):
            old = o.data
            key0 = old.get("zoo5_key") or old.name
            key = (key0, level)
            if key not in cache:
                if sp == "alpaca":
                    _, _, pose, coat = key0.split("_")[:4]
                    new = za.alpaca_web(pose, coat, level, decimate_mesh)     # 身、脖子、头分开减面，脸和外沿毛片在里面做
                    new.name = key0 + "_" + level
                else:
                    _, _, pose, kind = key0.split("_")[:4]
                    me = za.make_deer(pose, kind, voxel=0.012, web=True) if level == "desk" else bpy.data.meshes[key0 + "_web"]
                    T = tris_of(me)
                    new = decimate_mesh(me, min(1.0, TRI[level][sp] / T), key0 + "_" + level)
                    bake_deer(new, bpy.data.meshes[key0], "%s_%s_%s" % (pose, kind, level), 512)
                    za.smooth_all(new)
                new["zoo5_key"] = key0
                cache[key] = new
            o.data = cache[key]


SRC_MESH = {}                                  # 小动物原网格：两档都从原网格做，手机档不在电脑档上再减一遍


def src_mesh(o):
    return SRC_MESH.setdefault(o.name, o.data)


def swap_fish(level):
    """锦鲤换成有身子、尾鳍、背鳍、胸鳍和眼睛的小鱼（原素材减到 60 面像一团红纸）。"""
    cache = {}
    for a in animals():
        if a.get("species") != "koi":
            continue
        k = int(a.name.rsplit("_", 1)[1])
        for o in meshes_of(a):
            old = src_mesh(o)
            lo = Vector([min(v.co[i] for v in old.vertices) for i in range(3)])
            hi = Vector([max(v.co[i] for v in old.vertices) for i in range(3)])
            key = (k % 3, tuple(round(x, 3) for x in hi - lo), level)
            if key not in cache:
                mid = (lo + hi) / 2
                mid.z -= 0.04 / max(o.matrix_world.to_scale().z, 1e-6)      # 整条低 4 厘米、缩到九成，背不穿出水下网
                cache[key] = za.make_fish(mid, 0.9 * max(hi.x - lo.x, hi.y - lo.y), k % 3, level,
                                          "ZOO_鱼_%d_%s" % (k % 3, level))
            for i in range(len(o.material_slots)):
                o.material_slots[i].link = "DATA"
            o.data = cache[key]


def reduce_others(level):
    """猫狗兔鸭：先焊点（素材在贴图缝处是断开的），再减面，再做顺；金毛、小狗另修形（za.pet_web）。"""
    cache = {}
    for a in animals():
        sp = a.get("species")
        if sp in ("alpaca", "deer", "koi"):
            continue
        meshes = [q for q in meshes_of(a) if not q.name.endswith("_腿")]     # 鸭腿只有十来个面，不减
        T = sum(tris_of(src_mesh(q)) for q in meshes)
        for o in meshes:
            base = src_mesh(o)
            want = TRI[level][sp] * tris_of(base) / max(1, T)
            if any(m.type == "ARMATURE" for m in o.modifiers):
                o.data = base.copy()
                za.weld_mesh(o.data)
                r = want / max(1, tris_of(o.data))
                if r < 0.985:
                    apply_decimate_rigged(o, max(r, 0.012))
                za.weld_mesh(o.data, 1e-5, 0.0)
                print("小动物", level, a.get("asset"), o.name, "面", tris_of(o.data), "开口", za.open_edges(o.data), flush=True)
            else:
                key = (base.name, round(want))
                if key not in cache:
                    cache[key] = za.pet_web(base.copy(), a.get("asset"), want, level, decimate_mesh, base.name + "_" + level)
                    print("小动物", level, a.get("asset"), base.name, "面", tris_of(cache[key]), "开口", za.open_edges(cache[key]), flush=True)
                o.data = cache[key]


def card_tree(me, kind, level):
    """树换成：减面的树干 + 带透明边叶簇卡片（按原树叶子的位置撒，外形不变）。"""
    total = 1160 if level == "desk" else 232
    names = [m.name.lower() if m else "" for m in me.materials]
    leaf = {i for i, n in enumerate(names) if any(k in n for k in ("leaf", "leaves", "2_sided", "叶", "dl2x2", "blossom", "flower", "花"))}
    by = [0] * max(1, len(names))
    for p in me.polygons:
        by[p.material_index] += len(p.vertices) - 2
    if not leaf or sum(t for i, t in enumerate(by) if i not in leaf) > 4000:
        other = {i for i, n in enumerate(names) if not any(k in n for k in ("bark", "trunk", "trank", "wood", "stem", "干", "枝", "皮"))}
        leaf = other or leaf
    kit.log("树 %s %s：%s 叶槽 %s" % (kind, me.name, list(zip(names, by)), sorted(leaf)))
    cen, area = [], []
    for p in me.polygons:
        if p.material_index in leaf:
            cen.append(p.center[:])
            area.append(p.area)
    cen, area = np.array(cen), np.array(area)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in leaf], context="FACES")
    wood = bpy.data.meshes.new("_干")
    for m in me.materials:
        wood.materials.append(m)
    bm.to_mesh(wood)
    bm.free()
    want = 270 if level == "desk" else 72
    T = tris_of(wood)
    if T > want:
        wood = decimate_mesh(wood, want / T, "_干减")
    if tris_of(wood) > want * 1.6:                      # 减面压不下去（碎枝太多）：只留面积最大的那些面
        bm = bmesh.new()
        bm.from_mesh(wood)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        order = sorted(bm.faces, key=lambda f: -f.calc_area())
        bmesh.ops.delete(bm, geom=order[want:], context="FACES")
        wood = wood.copy()
        bm.to_mesh(wood)
        bm.free()
    k = (total - tris_of(wood)) // 2
    rng = np.random.default_rng(len(cen) % 9973)
    pick = cen[rng.choice(len(cen), size=k, p=area / area.sum())]
    lo, hi = np.percentile(cen, 1, axis=0), np.percentile(cen, 99, axis=0)
    mid = (lo + hi) / 2
    ax, ay, az = (hi - lo) / 2
    A = 4 * math.pi * (((ax * ay) ** 1.6 + (ax * az) ** 1.6 + (ay * az) ** 1.6) / 3) ** (1 / 1.6)
    half = math.sqrt(A * (1.9 if level == "desk" else 1.7) / (k * 4))
    V, F, N = [], [], []
    for c in pick:
        out = (c - mid) / np.array((ax, ay, az))
        out /= np.linalg.norm(out) + 1e-9
        n = out + rng.normal(0, 0.75, 3)
        n /= np.linalg.norm(n) + 1e-9
        t1 = np.cross(n, (0.0, 0.0, 1.0))
        if np.linalg.norm(t1) < 1e-3:
            t1 = np.cross(n, (1.0, 0.0, 0.0))
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(n, t1)
        a = rng.uniform(0, math.tau)
        u, v = t1 * math.cos(a) + t2 * math.sin(a), t2 * math.cos(a) - t1 * math.sin(a)
        s = half * rng.uniform(0.8, 1.25)
        i = len(V)
        V += [c - u * s - v * s, c + u * s - v * s, c + u * s + v * s, c - u * s + v * s]
        F.append((i, i + 1, i + 2, i + 3))
        nn = out * 0.75 + np.array((0.0, 0.0, 0.45))
        nn /= np.linalg.norm(nn)
        N += [tuple(nn)] * 4
    crown = bpy.data.meshes.new("ZOO_树冠_%s_%s" % (kind, level))
    crown.from_pydata([tuple(map(float, p)) for p in V], [], F)
    uv = crown.uv_layers.new(name="UVMap")
    for p in crown.polygons:
        for j, li in enumerate(p.loop_indices):
            uv.data[li].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[j]
        p.use_smooth = True
    crown.normals_split_custom_set_from_vertices(N)
    crown.materials.append(zt.leaf_mat(kind, 512 if level == "desk" else 256))
    crown.update()
    # 干和冠并成一个网格
    obs = []
    for d in (wood, crown):
        ob = bpy.data.objects.new("_并", d)
        bpy.context.scene.collection.objects.link(ob)
        obs.append(ob)
    if wood.uv_layers:
        wood.uv_layers[0].name = "UVMap"
    bpy.context.view_layer.update()
    with bpy.context.temp_override(active_object=obs[0], object=obs[0], selected_objects=obs, selected_editable_objects=obs):
        bpy.ops.object.join()
    res = obs[0].data
    res.name = "ZOO_网页树_%s_%s" % (kind, level)
    bpy.data.objects.remove(obs[0], do_unlink=True)
    return res


def trees(level):
    cache = {}
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("ZOO_树_")]
    if level == "mobile":
        rng = random.Random(3)
        near = [(-101, 67), (-99, 66), (-101, 59), (-103, 57), (-79, 117), (-86, 103), (-56, 71), (-45, 88), (-101, 74)]
        for o in list(objs):
            if not any(math.hypot(o.location.x - x, o.location.y - y) < 3.0 for x, y in near) and rng.random() < 0.6:
                bpy.data.objects.remove(o, do_unlink=True)
                objs.remove(o)
    for o in objs:
        src = o.get("src_mesh") or o.data.name
        o["src_mesh"] = src
        kind = o.name.split("_")[2]
        if src not in cache:
            cache[src] = card_tree(bpy.data.meshes[src], kind, level)
        o.data = cache[src]


def scatter(level):
    col = 1 if level == "desk" else 2
    for o in list(bpy.data.objects):
        for row in KEEP:
            if o.name.startswith(row[0]):
                # 手机档在桌面抽过的基础上再抽
                p = row[1] if level == "desk" else (row[2] / row[1] if row[1] else 0.0)
                if RNG.random() > p:
                    bpy.data.objects.remove(o, do_unlink=True)
                break


def merged_flora(level):
    for o in list(bpy.data.objects):
        if not o.name.startswith("ZOO_草花"):
            continue
        if level == "mobile":
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        rng = random.Random(11)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if rng.random() > 0.3], context="FACES")
        me = o.data.copy()
        bm.to_mesh(me)
        bm.free()
        o.data = me


def props(level):
    """矮篱、石头、草丛这类共用网格减面。"""
    ratio = {"desk": (("ZOO_矮篱", 0.5), ("ZOO_石_", 0.3), ("ZOO_蕨_", 0.6), ("ZOO_花_", 0.45), ("ZOO_草_", 0.5), ("ZOO_灌", 0.5)),
             "mobile": (("ZOO_矮篱", 0.18), ("ZOO_石_", 0.35), ("ZOO_蕨_", 0.5), ("ZOO_花_", 0.45), ("ZOO_草_", 0.5), ("ZOO_灌", 0.5))}[level]
    cache = {}
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        for pre, r in ratio:
            if o.data.name.startswith(pre) or (o.name.startswith(pre) and pre == "ZOO_矮篱"):
                key = o.data.name
                if key not in cache:
                    cache[key] = decimate_mesh(o.data, r, key + "_" + level)
                o.data = cache[key]
                break


def mobile_hay(coll):
    """手机档草垛：草捆按面铺 UV（0.6 米一张，同电脑档），藏住的面删掉；捆绳每根两条 2.5 厘米等宽长条：顶上一条、露在外的一侧一条。"""
    for o in coll.all_objects:
        if o.type != "MESH" or not o.name.startswith("ZOO_谷仓里_干草垛"):
            continue
        mw, back, turn = o.matrix_world, o.matrix_world.inverted(), o.matrix_world.to_3x3()
        for i, m in enumerate(o.data.materials):   # 草垛的料单独起名：打包按料名认图，不能和别处的草料重名
            if m and m.name in ("ZOO_干草", "ZOO_干草_旧"):
                nm = m.name.replace("ZOO_干草", "ZOO_干草垛")
                c = bpy.data.materials.get(nm)
                if c is None:
                    c = m.copy()
                    c.name = nm
                o.data.materials[i] = c
        rope = {i for i, m in enumerate(o.data.materials) if m and m.name == "ZOO_麻绳"}
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.normal_update()
        uv = bm.loops.layers.uv.verify()

        def islands(faces):
            left = set(faces)
            while left:
                grp, todo = [], [left.pop()]
                while todo:
                    f = todo.pop()
                    grp.append(f)
                    for e in f.edges:
                        for g in e.link_faces:
                            if g in left:
                                left.remove(g)
                                todo.append(g)
                pts = [mw @ v.co for f in grp for v in f.verts]
                yield grp, [min(q[k] for q in pts) for k in range(3)], [max(q[k] for q in pts) for k in range(3)]

        bales = list(islands(f for f in bm.faces if f.material_index not in rope))
        loops = list(islands(f for f in bm.faces if f.material_index in rope))
        ropemat = min(rope, default=0)

        def inside(q, me=None):
            return any(k != me and all(lo[j] - 0.025 < q[j] < hi[j] + 0.025 for j in range(3)) for k, (_, lo, hi) in enumerate(bales))

        old = [f for grp, _, _ in loops for f in grp]
        for k, (grp, _, _) in enumerate(bales):
            for f in grp:
                f.smooth = False
                n = (turn @ f.normal).normalized()
                if n.z < -0.9 or (n.z > 0.9 and all(inside(mw @ v.co + n * 0.04, k) for v in f.verts)):
                    old.append(f)
                    continue
                U = Vector((1, 0, 0)) if abs(n.z) > 0.9 else Vector((0, 0, 1)).cross(n).normalized()
                V = n.cross(U)
                for lp in f.loops:
                    q = mw @ lp.vert.co
                    lp[uv].uv = (q.dot(U) / 0.6, q.dot(V) / 0.6)

        def quad(pts, n):
            f = bm.faces.new([bm.verts.new(back @ Vector(q)) for q in pts])
            f.material_index, f.smooth = ropemat, False
            f.normal_update()
            if (turn @ f.normal).dot(n) < 0:
                f.normal_flip()

        for _, lo, hi in loops:
            mx, mz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
            x0, x1 = mx - 0.0125, mx + 0.0125
            free = [(y, d) for y, d in ((lo[1], -1), (hi[1], 1)) if not inside((mx, y + d * 0.035, mz))]
            if not free and all(inside((mx, y, hi[2] + 0.04)) for y in (lo[1] + 0.01, hi[1] - 0.01)):
                continue  # 整根压在里面
            quad(((x0, lo[1], hi[2]), (x1, lo[1], hi[2]), (x1, hi[1], hi[2]), (x0, hi[1], hi[2])), Vector((0, 0, 1)))
            if free:
                y, d = min(free, key=lambda t: abs(t[0] + t[1] - 91.0))
                quad(((x0, y, lo[2]), (x1, y, lo[2]), (x1, y, hi[2]), (x0, y, hi[2])), Vector((0, d, 0)))
        bmesh.ops.delete(bm, geom=old, context="FACES")
        bm.to_mesh(o.data)
        bm.free()


def mobile_env():
    """手机档：地面和路、池沿、长椅等再减面。"""
    cache = {}
    for o in bpy.data.objects:
        if o.type != "MESH" or o.get("species") or (o.parent is not None and o.parent.name.startswith("ANIM_")):
            continue
        r = None
        if o.name.startswith("ZOO_地面_草地"):
            r = 0.25
        elif o.name.startswith(("ZOO_鱼鸭池", "ZOO_池沿", "ZOO_土路", "ZOO_长椅", "ZOO_芦苇", "ZOO_羊驼小山坡",
                                 "ZOO_草捆")) and len(o.data.polygons) > 12:
            r = 0.4
        if r:
            key = (o.data.name, r)
            if key not in cache:
                cache[key] = decimate_mesh(o.data, r, o.data.name + "_m")
            o.data = cache[key]


def shrink_textures(level):
    """贴图降档：桌面底色 1024、法线和粗糙 512；手机底色 512、不带法线和粗糙贴图。"""
    if level == "mobile":
        for m in bpy.data.materials:
            if not m.use_nodes or "羊驼" in m.name:
                continue
            nt = m.node_tree
            for n in list(nt.nodes):
                if n.type == "NORMAL_MAP":
                    for lk in list(n.outputs[0].links):
                        nt.links.remove(lk)
            b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b is not None:
                for nm in ("Roughness", "Metallic"):
                    for lk in list(b.inputs[nm].links):
                        nt.links.remove(lk)
                        b.inputs[nm].default_value = 0.85 if nm == "Roughness" else 0.0
    for img in bpy.data.images:
        if not img.size[0]:
            continue
        low = img.name.lower()
        aux = any(k in low for k in ("normal", "nrm", "rough", "_ao", "metal", "spec"))
        lim = (512 if aux else 1024) if level == "desk" else (256 if aux else 512)
        if not any(k in low for k in ("grass", "ground", "dirt", "chips", "gravel", "牌", "sign", "r5_signs")) and level == "desk" and not aux:
            lim = 512
        if "sign" in low:
            lim = 1024 if level == "desk" else 512
        w, h = img.size
        if max(w, h) > lim:
            k = lim / max(w, h)
            img.scale(max(1, int(w * k)), max(1, int(h * k)))


def posts():
    plain = {}
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.name.startswith("ZOO_柱源"):
            me = o.data
            if me.name not in plain:
                xs = [v.co.x for v in me.vertices]
                zz = [v.co.z for v in me.vertices]
                w, h = max(xs) - min(xs), max(zz) - min(zz)
                b = kit.box((w, w, h), (0, 0, 0), 0, me.materials[0], "ZOO_柱简", anchor="bottom")
                plain[me.name] = b.data
                bpy.data.objects.remove(b, do_unlink=True)
            o.data = plain[me.name]


def area_of(o):
    if any(m.type != "ARMATURE" for m in o.modifiers):
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    else:
        me = o.data
    a = np.empty(len(me.polygons), np.float32)
    me.polygons.foreach_get("area", a)
    return float(a.sum())


def solid_snapshot(coll):
    """花草和动物以外每一件现在用的网格和面积。"""
    bpy.context.view_layer.update()
    snap = {}
    for o in coll.all_objects:
        if o.type != "MESH" or o.get("species") or (o.parent is not None and o.parent.name.startswith("ANIM_")):
            continue
        if any(m.type == "ARMATURE" for m in o.modifiers) or FLORA.search(o.name) or FLORA.search(o.data.name):
            continue
        snap[o.name] = (o.data, area_of(o))
    return snap


def shrunk(snap):
    """比快照里少了一成以上面积的件（名字、现面积、原面积）。"""
    bpy.context.view_layer.update()
    out = []
    for name, (me, a) in snap.items():
        o = bpy.data.objects.get(name)
        now = area_of(o) if o is not None else 0.0
        if a > 0.01 and now < 0.9 * a:
            out.append((name, now, a))
    return out


def fit_budget(level, coll, limit, protect=()):
    """按场景里实际三角数收口：超了就从占得最多的件开始减面（围栏、网、牌、树冠、碰撞盒不动）。"""
    skip = ("网", "ZOO_树_", "ZOO_碰撞", "ZOO_草花", "ZOO_柱")
    skip_in = ("牌", "栏", "门", "剪影", "水面", "_水", "顶网", "格栅", "谷仓里")
    if level == "mobile":
        skip_in += ("墙", "横木", "屋", "棚", "槽", "草捆", "草料架")
        done = set()
        for o in coll.all_objects:                    # 柱子看不见的底面去掉
            if o.type == "MESH" and o.data.name.startswith("ZOO_柱") and o.data.name not in done:
                done.add(o.data.name)
                bm = bmesh.new()
                bm.from_mesh(o.data)
                bm.normal_update()
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.9], context="FACES")
                bm.to_mesh(o.data)
                bm.free()
    def count(o):                                     # 带修改器的要按算出来的网格数
        if any(m.type != "ARMATURE" for m in o.modifiers):
            ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            return tris_of(ev.data)
        return tris_of(o.data)

    if level == "mobile":
        for o in coll.all_objects:                    # 倒角在手机上看不出来
            for m in list(o.modifiers):
                if m.type == "BEVEL":
                    o.modifiers.remove(m)
    bpy.context.view_layer.update()
    for turn in range(6):
        objs = [o for o in coll.all_objects if o.type == "MESH"]
        total = sum(count(o) for o in objs)
        kit.log("%s 场景三角 %d（第 %d 轮，限 %d）" % (level, total, turn, limit))
        if total <= limit:
            return
        share = {}
        for o in objs:
            if o.name.startswith(skip) or any(k in o.name for k in skip_in) or any(m.type == "ARMATURE" for m in o.modifiers):
                continue
            if o.get("species") or (o.parent is not None and o.parent.name.startswith("ANIM_")):
                continue                              # 动物不在这里再减
            if o.name in protect or (o.name.startswith("ZOO_地面") and o.data.name.endswith("_减_减")):
                continue                              # 换回来的件不再减；地面最多减两回
            if o.data.shape_keys or tris_of(o.data) <= 40:
                continue
            share.setdefault(o.data, []).append(o)
        big = sorted(share.items(), key=lambda kv: -tris_of(kv[0]) * len(kv[1]))
        need, got = total - limit, 0
        for me, users in big:
            T = tris_of(me)
            new = decimate_mesh(me, 0.68, me.name + "_减")
            got += (T - tris_of(new)) * len(users)
            for o in users:
                o.data = new
            if got >= need * 1.05:
                break


def check_images(coll, when):
    """料里挂着的图一张都不许读不到：读不到就停下，不许导出后被当空引用悄悄删掉。"""
    mats = {s.material for o in coll.all_objects if o.type == "MESH" for s in o.material_slots if s.material}
    bad = sorted({"%s←%s" % (m.name, n.image.filepath or n.image.name) for m in mats if m.use_nodes
                  for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not n.image.size[0]})
    if bad:
        raise RuntimeError("%s有 %d 处贴图读不到：%s" % (when, len(bad), "；".join(bad[:8])))


def drop_empty_textures(path):
    """有意不带图的贴图槽（手机档的阴影图），导出后只剩空引用：连引用一起删掉。返回删了几处。"""
    with open(path, "rb") as f:
        raw = f.read()
    n = struct.unpack("<I", raw[12:16])[0]
    js = json.loads(raw[20:20 + n].decode("utf-8"))
    tail = raw[20 + n:]
    tx = js.get("textures", [])
    bad = {i for i, t in enumerate(tx) if "source" not in t
           and not any("source" in e for e in t.get("extensions", {}).values())}
    if not bad:
        return 0
    new_id = {old: k for k, old in enumerate(i for i in range(len(tx)) if i not in bad)}
    gone = 0

    def walk(d):
        nonlocal gone
        if isinstance(d, dict):
            for key in list(d):
                v = d[key]
                if key.endswith("Texture") and isinstance(v, dict) and "index" in v:
                    if v["index"] in bad:
                        del d[key]
                        gone += 1
                        continue
                    v["index"] = new_id[v["index"]]
                walk(v)
        elif isinstance(d, list):
            for v in d:
                walk(v)

    walk(js.get("materials", []))
    js["textures"] = [t for i, t in enumerate(tx) if i not in bad]
    body = json.dumps(js, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body += b" " * (-len(body) % 4)
    with open(path, "wb") as f:
        f.write(raw[:8] + struct.pack("<II", 20 + len(body) + len(tail), len(body)) + raw[16:20] + body + tail)
    return gone


def trim_flora(path, limit):
    """超预算只从花草上省：成批摆放的少摆几份，树叶卡片抽掉一些。节点、名字、键、墙板都不动。"""
    with open(path, "rb") as f:
        raw = bytearray(f.read())
    n = struct.unpack_from("<I", raw, 12)[0]
    js = json.loads(raw[20:20 + n].decode("utf-8"))
    base = 20 + n + 8
    A, V, M = js["accessors"], js["bufferViews"], js["meshes"]
    SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
    WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def rows(i):                                       # 一个 accessor 里每个元素在文件里的字节段
        a, v = A[i], V[A[i]["bufferView"]]
        one = SIZE[a["componentType"]] * WIDE[a["type"]]
        step = v.get("byteStride", one)
        start = base + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return [(start + k * step, one) for k in range(a["count"])]

    blob = bytearray(raw[base:base + struct.unpack_from("<I", raw, 20 + n)[0]])

    def pick_acc(i, pick, target=None):                # 挑出来的另存一段（原数据可能几处共用，不能原地改）
        r = rows(i)
        data = b"".join(bytes(raw[r[j][0]:r[j][0] + r[j][1]]) for j in pick)
        blob.extend(bytes(-len(blob) % 4))
        V.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data), **({"target": target} if target else {})))
        blob.extend(data)
        a = {k: v for k, v in A[i].items() if k not in ("bufferView", "byteOffset", "count", "min", "max")}
        A.append(dict(a, bufferView=len(V) - 1, count=len(pick)))
        return len(A) - 1

    def spread(count, keep):
        return [int(k * count / keep) for k in range(keep)]

    def tris(mi):
        return sum(A[q["indices"]]["count"] // 3 for q in M[mi]["primitives"])

    total, groups, copies, trees = 0, [], {}, []
    for nd in js["nodes"]:
        if "mesh" not in nd:
            continue
        ext = nd.get("extensions", {}).get("EXT_mesh_gpu_instancing")
        k = A[next(iter(ext["attributes"].values()))]["count"] if ext else 1
        total += tris(nd["mesh"]) * k
        name = M[nd["mesh"]].get("name", "")
        copies[nd["mesh"]] = copies.get(nd["mesh"], 0) + k
        if ext and FLORA.search(name) and "网页树" not in name and "石" not in name:     # 石子不是花草，不省
            w = 0.6 if "矮篱" in name else 1.0
            groups.append((ext["attributes"], k, tris(nd["mesh"]), w))
    for mi, me in enumerate(M):
        if "网页树" in me.get("name", "") and mi in copies:
            for q in me["primitives"]:
                if "叶簇" in js["materials"][q["material"]].get("name", ""):
                    trees.append((q, A[q["indices"]]["count"] // 6, copies[mi]))
    if total <= limit:
        return dict(before=total, after=total, cut=0.0)

    def plan(s):
        g = [max(1, round(k * (1 - s * w))) for _, k, _, w in groups]
        t = [max(1, round(cards * (1 - 0.55 * s))) for _, cards, _ in trees]
        out = total - sum((k - keep) * tri for (_, k, tri, _), keep in zip(groups, g))
        out -= sum((cards - keep) * 2 * c for (_, cards, c), keep in zip(trees, t))
        return out, g, t

    for step in range(1, 21):
        after, g, t = plan(step * 0.05)
        if after <= limit:
            break
    for (attrs, k, _, _), keep in zip(groups, g):
        pick = spread(k, keep)
        for key in list(attrs):
            attrs[key] = pick_acc(attrs[key], pick)
    for (q, cards, _), keep in zip(trees, t):
        q["indices"] = pick_acc(q["indices"], [c * 6 + j for c in spread(cards, keep) for j in range(6)], 34963)
    blob.extend(bytes(-len(blob) % 4))
    js["buffers"][0]["byteLength"] = len(blob)
    body = json.dumps(js, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body += b" " * (-len(body) % 4)
    with open(path, "wb") as f:
        f.write(bytes(raw[:8]) + struct.pack("<I", 28 + len(body) + len(blob)) + struct.pack("<I", len(body)) + bytes(raw[16:20]) + body
                + struct.pack("<I", len(blob)) + b"BIN\x00" + bytes(blob))
    return dict(before=total, after=after, cut=round(step * 0.05, 2))


def glb_tris(path):
    with open(path, "rb") as f:
        f.read(12)
        clen, _ = struct.unpack("<II", f.read(8))
        js = json.loads(f.read(clen).decode("utf-8"))
    acc = js.get("accessors", [])
    mt, mn = [], []
    for m in js.get("meshes", []):
        t = 0
        for p in m["primitives"]:
            t += (acc[p["indices"]]["count"] if "indices" in p else acc[p["attributes"]["POSITION"]]["count"]) // 3
        mt.append(t)
        mn.append(m.get("name", "?"))
    total, by = 0, {}
    for n in js.get("nodes", []):
        if "mesh" in n:
            k = 1
            ext = n.get("extensions", {}).get("EXT_mesh_gpu_instancing")
            if ext:
                k = acc[next(iter(ext["attributes"].values()))]["count"]
            total += mt[n["mesh"]] * k
            key = mn[n["mesh"]].split(".")[0]
            by[key] = by.get(key, 0) + mt[n["mesh"]] * k
    anim_nodes = [n["name"] for n in js.get("nodes", []) if n.get("name", "").startswith("ANIM_")]
    kit.log("大头：" + "，".join("%s %d" % kv for kv in sorted(by.items(), key=lambda x: -x[1])[:40]))
    return dict(tris=total, images=len(js.get("images", [])), skins=len(js.get("skins", [])),
                animations=[a.get("name") for a in js.get("animations", [])], anim_nodes=len(anim_nodes),
                nodes=len(js.get("nodes", [])), size_mb=round(os.path.getsize(path) / 1e6, 2))


def main():
    t0 = time.time()
    # 算图的电脑 试建把 .blend 存在草稿夹、原位置只留链接；图的相对路径按草稿夹算，所以要按真实位置打开
    bpy.ops.wm.open_mainfile(filepath=os.path.realpath(os.path.join(OUT, CODE + ".blend")))
    coll = bpy.data.collections[CODE]
    kit.use(coll)
    check_images(coll, "打开后")
    for a in list(bpy.data.actions):
        if a.name not in KEEP_ACTIONS and a.users == 0 or a.name in ("0|play_dead_0", "0|rollover_0", "0|shake_0"):
            bpy.data.actions.remove(a)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, 60
    for o in list(bpy.data.objects):            # 草皮发生器和粒子毛发网页不要
        if o.get("x_turf"):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        for md in list(o.modifiers):
            if md.type == "PARTICLE_SYSTEM":
                o.modifiers.remove(md)
        if o.get("role") == "collider":
            o.hide_render = False
            o.hide_viewport = False
            o.hide_set(False)
    web = {}
    orig = solid_snapshot(coll)
    trough = {o.name: o.data for o in coll.all_objects if o.type == "MESH" and "喂食槽" in o.name}
    desk = {}
    for level, fn, key in (("desk", CODE + ".glb", "desk"), ("mobile", CODE + "-手机.glb", "mobile")):
        swap_animals(level)
        reduce_others(level)
        swap_fish(level)
        trees(level)
        scatter(level)
        merged_flora(level)
        props(level)
        shrink_textures(level)
        if level == "desk":
            posts()
        else:
            mobile_env()
            mobile_hay(coll)
        fit_budget(level, coll, 324300 if level == "desk" else MOBILE_LIMIT)
        if level == "desk":
            desk = solid_snapshot(coll)
            for name, now, a in shrunk(orig):
                kit.log("电脑档对高精版少过一成：%s %.2f→%.2f 平米" % (name, a, now))
        else:
            for name, me in trough.items():
                bpy.data.objects[name].data = me
                kit.log("喂食槽用高精版网格：%s" % name)
            keep = set(trough)
            for turn in range(4):
                bad = shrunk(desk)
                for name, now, a in bad:
                    o = bpy.data.objects.get(name)
                    if o is None:
                        kit.log("手机档没了：%s" % name)
                        continue
                    o.data = desk[name][0]
                    keep.add(name)
                    kit.log("换回电脑档网格：%s %.2f→%.2f 平米" % (name, now, a))
                fit_budget(level, coll, MOBILE_LIMIT, keep)
                if not bad:
                    break
            kit.log("换回后还少一成的件 %d" % len(shrunk(desk)))
        kit.log("%s 减面完成 %.1f 秒" % (level, time.time() - t0))
        if level == "desk" and MOBILE_ONLY:
            kit.log("只重导手机档：电脑档不写")
            continue
        p = os.path.join(OUT, fn)
        check_images(coll, "%s 导出前" % level)
        kit.export_glb(p, coll, root=CODE, image_format="WEBP")
        kit.log("%s 删空贴图引用 %d 处" % (level, drop_empty_textures(p)))
        if level == "mobile":
            kit.log("超了从花草上省：%s" % trim_flora(p, MOBILE_LIMIT))
        web[key] = glb_tris(p)
        kit.log("%s 导出 %.1f 秒：%s" % (level, time.time() - t0, web[key]))
    sp = os.path.join(OUT, CODE + ".stats.json")
    st = json.load(open(sp, encoding="utf-8")) if os.path.isfile(sp) else {}
    st.setdefault("web", {}).update(web)
    st["web_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("网页版：", json.dumps(web, ensure_ascii=False))


main()

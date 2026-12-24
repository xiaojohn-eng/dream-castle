# -*- coding: utf-8 -*-
"""换材质.py —— 照 渲染/材质替换表.json 换材质（照抄 连出.py 的 obj_block_map … apply_material_table，给 泼溅图.py 用）。
shortcut：和 连出.py 各一份，改规则时两处一起改；第二段有空就让 连出.py 也改成 import 这里。
"""
import os
import time

import bpy

import ggr


def log(msg):
    print("[换材质 %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def obj_block_map(loaded):
    m = {}
    for code, info in loaded.items():
        for cn in info.get("collections") or []:
            c = bpy.data.collections.get(cn)
            if c is None:
                continue
            for o in c.all_objects:
                m.setdefault(o.name, code)
    return m


def _mat_textures(m):
    out = []
    if m and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                out.append(os.path.basename(n.image.filepath or n.image.name))
    return out


def _mat_match(m, match):
    if m is None:
        return False
    if any(w in m.name for w in match.get("material_name_contains", [])):
        return True
    tx = _mat_textures(m)
    return any(w in t for w in match.get("texture_contains", []) for t in tx)


def _indoor_tile(spec):
    import mat
    base = mat.get(spec.get("库材质", "大理石拼花_灰白"))
    nm = spec.get("名", "渲染_室内哑光石砖")
    m = bpy.data.materials.get(nm)
    if m:
        return m
    m = base.copy()
    m.name = nm
    rmin = spec.get("粗糙度下限")
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is not None and rmin:
        r = b.inputs["Roughness"]
        if r.is_linked:
            mx = m.node_tree.nodes.new("ShaderNodeMath")
            mx.operation = "MAXIMUM"
            mx.inputs[1].default_value = rmin
            m.node_tree.links.new(r.links[0].from_socket, mx.inputs[0])
            m.node_tree.links.new(mx.outputs[0], r)
        else:
            r.default_value = max(r.default_value, rmin)
    return m


def apply_material_table(table, loaded):
    """照 渲染/材质替换表.json 换：只换范围内物体的槽；草坪改共享材质本身；草簇不渲染。返回每条规则改了几处。"""
    import 草坪h24
    res = {}
    if not table:
        return res
    ob = obj_block_map(loaded)
    for rule in table.get("rules", []):
        rid = rule.get("id", "?")
        match = rule.get("match", {})
        scope = rule.get("scope", {})
        n = 0
        if rule.get("action") == "透影":                         # 暗房：玻璃、灯罩对阴影射线透明（不加灯）
            for m in list(bpy.data.materials):
                if not (m.users and m.node_tree) or m.get("shadow_pass"):
                    continue
                hit = (match.get("透射材质") and ggr.rp._is_glassy(m)) or any(
                    w in m.name for w in match.get("material_name_contains", []))
                if not hit:
                    continue
                nt = m.node_tree
                out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None) or \
                    next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), None)
                if out is None or not out.inputs["Surface"].is_linked:
                    continue
                surf = out.inputs["Surface"].links[0].from_socket
                lp = nt.nodes.new("ShaderNodeLightPath")
                tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                mix = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs[0])
                nt.links.new(surf, mix.inputs[1])
                nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
                nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
                m["shadow_pass"] = 1
                n += 1
        elif rule.get("action") == "盒投影":                     # 岩石：贴图改三向投影，坐标改物体坐标
            blend = (rule.get("new") or {}).get("混合", 0.25)
            for m in list(bpy.data.materials):
                if not (m.users and m.node_tree and _mat_match(m, match)) or m.get("box_proj"):
                    continue
                nt = m.node_tree
                tc = nt.nodes.new("ShaderNodeTexCoord")
                for nd in nt.nodes:
                    if nd.type != "TEX_IMAGE":
                        continue
                    nd.projection = "BOX"
                    nd.projection_blend = blend
                    v = nd.inputs["Vector"]
                    src = v.links[0].from_node if v.is_linked else None
                    if src is not None and src.type == "MAPPING":   # 保留原缩放，只把它的输入从 UV 换成物体坐标
                        nt.links.new(tc.outputs["Object"], src.inputs["Vector"])
                    else:
                        nt.links.new(tc.outputs["Object"], v)
                m["box_proj"] = 1
                n += 1
        elif rule.get("action"):                                 # 草簇：不渲染
            words = match.get("object_name_contains", [])
            mwords = match.get("mesh_name_contains", [])
            lim = match.get("最大尺寸_m", 1.5)
            excl = match.get("排除名含", [])
            for o in bpy.context.scene.objects:
                if o.type != "MESH" or o.hide_render or max(o.dimensions) >= lim:
                    continue
                if any(w in o.name for w in excl):
                    continue
                if any(w in o.name for w in words) or any(w in o.data.name for w in mwords):
                    o.hide_render = True
                    n += 1
        elif scope.get("all"):                                   # 草坪：改共享材质
            for m in list(bpy.data.materials):
                if m.users and _mat_match(m, match):
                    n += bool(草坪h24.lawn_material(m))
        else:                                                    # 室内石砖：只换范围内物体的槽
            hit = {m.name for m in bpy.data.materials if m.users and _mat_match(m, match)}
            if hit:
                new = _indoor_tile(rule.get("new", {}))
                blocks = set(scope.get("blocks", []))
                rooms = tuple(scope.get("or_room_prefix", []))
                labels = scope.get("or_label_contains", [])
                for o in bpy.context.scene.objects:
                    if o.type != "MESH" or not o.material_slots:
                        continue
                    inside = (ob.get(o.name) in blocks or (rooms and str(o.get("room", "")).startswith(rooms))
                              or any(w in str(o.get("label_zh", "")) for w in labels))
                    if not inside:
                        continue
                    for s in o.material_slots:
                        if s.material and s.material.name in hit:
                            s.link = "OBJECT"
                            s.material = new
                            n += 1
        res[rid] = n
    log("材质替换：%s" % res)
    return res

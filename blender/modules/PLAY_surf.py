"""给平色料贴纹理（网页版也看得见）：原色当系数 × 近白纹理图 + 法线 + 糙度。
手机版只带颜色图（256）。小灯泡、灯罩、镜面、玻璃保持纯色。"""
import os
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "assets", "r5", "PLAY", "tex")

TILE = {"paint": 0.8, "wood": 0.9, "cloth": 0.25, "grain": 1.2, "brick": 0.96}
NAMED = {
    "wood": ("PLAY_奶油木", "PLAY_木色", "PLAY_木台", "PLAY_树干"),
    "cloth": ("PLAY_小熊毛", "PLAY_小熊嘴", "PLAY_蹦床网", "PLAY_粉彩带", "PLAY_蓝彩带"),
    "grain": ("PLAY_树皮土", "PLAY_花土", "PLAY_花土2", "PLAY_碎石", "PLAY_混凝土", "PLAY_台基", "PLAY_陶盆", "PLAY_爆米花",
              "PLAY_爆米花黄", "PLAY_蛋筒", "PLAY_花间土", "PLAY_花坛压顶", "PLAY_石灰白", "PLAY_瓦红", "PLAY_瓦红浅"),
    "brick": ("PLAY_花坛砖", "PLAY_砖红", "PLAY_城堡奶黄"),
}
EXTRA = {"PLAY_花草地": "meadow", "PLAY_广场铺装": "plaza", "PLAY_彩画图集": "rides", "PLAY_风车帆布": "s_cloth"}


def category(name):
    base = name.split(".")[0]
    for cat, names in NAMED.items():
        if base in names:
            return cat
    if base.startswith("PLAY_垫"):
        return "grain"
    if base.startswith("PLAY_旗"):
        return "cloth"
    return "paint"


def principled(m):
    if not m or not m.use_nodes:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def keep_flat(m, b):
    base = m.name.split(".")[0]
    if base.startswith("PLAY_灯_") or "灯罩" in base or "镜" in base or "碰撞" in base:
        return True
    if b.inputs["Alpha"].default_value < 0.99 or b.inputs["Transmission Weight"].default_value > 0.01:
        return True
    e = b.inputs["Emission Color"].default_value
    return b.inputs["Emission Strength"].default_value > 0.01 and max(e[0], e[1], e[2]) > 0.01


def _img(nt, fn, data):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX, fn), check_existing=True)
    if data:
        t.image.colorspace_settings.name = "Non-Color"
    return t


def add_relief(m, stem, strength=1.0):
    """法线图 + 糙度图（糙度 = 原值/0.85 × 图的绿通道）。"""
    nt = m.node_tree
    b = principled(m)
    if not b.inputs["Normal"].is_linked:
        t = _img(nt, stem + "_n.jpg", True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = strength
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if not b.inputs["Roughness"].is_linked:
        rough = b.inputs["Roughness"].default_value
        t = _img(nt, stem + "_r.jpg", True)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = min(1.0, rough / 0.85)
        nt.links.new(t.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], mul.inputs[0])
        nt.links.new(mul.outputs[0], b.inputs["Roughness"])


def tint(m, cat, lo):
    nt = m.node_tree
    b = principled(m)
    base = list(b.inputs["Base Color"].default_value)
    t = _img(nt, "s_%s_c%s.jpg" % (cat, "_s" if lo else ""), False)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = (min(1.0, base[0] * 1.07), min(1.0, base[1] * 1.07), min(1.0, base[2] * 1.07), 1.0)
    nt.links.new(t.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    if not lo:
        add_relief(m, "s_" + cat, 0.8 if cat == "paint" else 1.0)


def box_uv(me, cats):
    """只改贴了新纹理的面：按法线方向做盒投影，按真尺寸铺。"""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.uv
    V = me.vertices
    for p in me.polygons:
        cat = cats.get(p.material_index)
        if cat is None:
            continue
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        i, j = ((1, 2), (0, 2), (0, 1))[ax]
        pts = [V[v].co for v in p.vertices]
        if cat == "wood":          # 木纹顺着长边
            if max(q[j] for q in pts) - min(q[j] for q in pts) > max(q[i] for q in pts) - min(q[i] for q in pts):
                i, j = j, i
        t = TILE[cat]
        for li, q in zip(p.loop_indices, pts):
            uv[li].vector = (q[i] / t, q[j] / t)


def texturize(coll, lo):
    objs = [o for o in coll.all_objects if o.type == "MESH" and o.get("role") != "collider"]
    done, conv = set(), {}
    for o in objs:
        for m in o.data.materials:
            if not m or m.name in done:
                continue
            done.add(m.name)
            b = principled(m)
            if not b:
                continue
            base = m.name.split(".")[0]
            if b.inputs["Base Color"].is_linked:
                if not lo and base in EXTRA:
                    add_relief(m, EXTRA[base])
                elif not lo and base.startswith("PLAY_花毯"):   # 含稀花毯
                    add_relief(m, "s_grain", 0.8)
                continue
            if keep_flat(m, b):
                continue
            conv[m.name] = category(m.name)
            tint(m, conv[m.name], lo)
    seen = set()
    for o in objs:
        me = o.data
        if me.name in seen:
            continue
        seen.add(me.name)
        cats = {i: conv[m.name] for i, m in enumerate(me.materials) if m and m.name in conv}
        if cats:
            box_uv(me, cats)
    return len(conv)

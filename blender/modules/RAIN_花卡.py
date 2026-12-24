# -*- coding: utf-8 -*-
"""把每种细花从正上方拍成透明底小图（给网页、手机版的贴片用），顺便记下尺寸。
跑：python3 blender/run_blender.py blender/modules/RAIN_花卡.py ；再用 _work_rain/v4/atlas.py 拼成图集。"""
import json
import math
import os
import sys

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import bpy   # noqa: E402
import kit   # noqa: E402
import RAIN_flora_hi as H   # noqa: E402

OUT = os.path.join(ROOT, "_work_rain", "v4", "cards")
os.makedirs(OUT, exist_ok=True)
kit.reset_scene()
sc = bpy.context.scene


def vc(name, emis=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    at = nt.nodes.new("ShaderNodeVertexColor")
    at.layer_name = "Col"
    nt.links.new(at.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.6
    bs.inputs["Specular IOR Level"].default_value = 0.2
    if emis:
        nt.links.new(at.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emis
    return m


mats = [vc("card_leaf"), vc("card_glow", 0.45), vc("card_glow2", 0.45)]
scan = vc("card_scan")
nt = scan.node_tree
bs = nt.nodes.get("Principled BSDF")
tx = nt.nodes.new("ShaderNodeTexImage")
tx.image = bpy.data.images.load(os.path.join(ROOT, "assets", "r5", "RAIN", "扫描叶.jpg"))
mx = nt.nodes.new("ShaderNodeMix")
mx.data_type = "RGBA"
mx.blend_type = "MULTIPLY"
mx.inputs[0].default_value = 1.0
at = next(n for n in nt.nodes if n.type == "VERTEX_COLOR")
nt.links.new(tx.outputs["Color"], mx.inputs[6])
nt.links.new(at.outputs["Color"], mx.inputs[7])
nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.95, 0.96, 1.0, 1)
bg.inputs[1].default_value = 0.55
sun = bpy.data.lights.new("s", "SUN")
sun.energy = 2.4
sun.color = (1.0, 0.95, 0.86)
so = bpy.data.objects.new("s", sun)
sc.collection.objects.link(so)
so.rotation_euler = (math.radians(38), math.radians(22), 0)
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
co = bpy.data.objects.new("c", cam)
sc.collection.objects.link(co)
sc.camera = co
sc.render.engine = "BLENDER_EEVEE"
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = 408
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Standard"
try:
    sc.eevee.use_shadows = True
    sc.eevee.taa_render_samples = 24
except Exception:   # noqa: BLE001
    pass

info = {}
for key in H.KINDS:
    me, _ = H.build(key, mats, scan)
    o = bpy.data.objects.new(key, me)
    sc.collection.objects.link(o)
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    size = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.03
    co.location = (cx, cy, 2.0)
    co.rotation_euler = (0, 0, 0)
    cam.ortho_scale = size
    sc.render.filepath = os.path.join(OUT, key + ".png")
    bpy.ops.render.render(write_still=True)
    info[key] = dict(cx=cx, cy=cy, size=size, zmax=max(zs), zmin=min(zs), tris=sum(len(p.vertices) - 2 for p in me.polygons))
    bpy.data.objects.remove(o, do_unlink=True)
json.dump(info, open(os.path.join(OUT, "cards.json"), "w"), indent=1)
print("花卡完成", len(info), "种；细模三角", {k: v["tris"] for k, v in info.items()})

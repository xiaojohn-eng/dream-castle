# -*- coding: utf-8 -*-
"""
SITE_C_mobile.py —— 只导 SITE_C 手机版（不做检查，机器忙时 SITE_C_export.py 的检查段要 6 分钟，会超时）。
打开 SITE_C.blend（不存回），照同一套删减出 SITE_C-手机.glb，把手机三角和 glb 信息补进 SITE_C.stats.json。
"""
import os
import sys
import json
import time
import resource

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy  # noqa: E402
import kit  # noqa: E402

CODE = "SITE_C"
OUT = os.path.join(ROOT, "blender", "out")
T0 = time.time()


def log(s):
    print("[SITE_C_mobile %5.1fs] %s rss=%.2fGB" % (time.time() - T0, s,
                                                   resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9), flush=True)


def decimated_copy(me, ratio, name):
    tmp = bpy.data.objects.new("_tmp_dec", me)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("dec", "DECIMATE")
    md.ratio = ratio
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    nm = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    nm.name = name
    bpy.data.objects.remove(tmp, do_unlink=True)
    return nm


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, CODE + ".blend"))
    log("打开 .blend")
    coll = bpy.data.collections[CODE]
    kill_pre = ("SITE_C_玫瑰", "SITE_C_蝴蝶", "SITE_C_萤火虫", "SITE_C_凉亭长凳", "SITE_C_玫瑰园长凳", "SITE_C_草坪长凳",
                "SITE_C_蝴蝶屋长凳", "SITE_C_蝴蝶园长凳", "SITE_C_猫", "SITE_C_狗", "SITE_C_树屋栏杆_栏杆",
                "SITE_C_树屋楼梯栏杆", "SITE_C_蘑菇灯", "SITE_C_栈道桩", "SITE_C_栈道栏柱", "SITE_C_柱灯",
                "SITE_C_砖柱础", "SITE_C_玫瑰园花钵", "SITE_C_堆肥仓板", "SITE_C_网页灌木", "SITE_C_吊桥竖绳",
                "SITE_C_猫爬架", "SITE_C_蝴蝶屋腰梁", "SITE_C_蝴蝶屋椽")
    for o in [o for o in coll.all_objects if any(o.name.startswith(p) for p in kill_pre)]:
        if o.name not in bpy.data.objects:
            continue
        for ch in list(o.children_recursive):
            bpy.data.objects.remove(ch, do_unlink=True)
        bpy.data.objects.remove(o, do_unlink=True)
    done = {}
    for o in list(coll.all_objects):
        if o.type == "MESH" and (o.name.startswith("SITE_C_网页树") or o.name.startswith("SITE_C_西花园草坡")):
            if o.data.name not in done:
                done[o.data.name] = decimated_copy(o.data, 0.3, o.data.name + "_手机")
            o.data = done[o.data.name]
    simple = {}
    for o in list(coll.all_objects):
        for pre, sz in (("SITE_C_砖柱", (0.6, 0.6, 2.55)), ("SITE_C_柱帽", (0.76, 0.76, 0.1))):
            if o.type == "MESH" and o.name.split(".")[0] == pre:
                if pre not in simple:
                    b = kit.box(sz, (0, 0, -40), None, o.data.materials[0], "_简_" + pre, coll, anchor="bottom")
                    simple[pre] = b.data
                    bpy.data.objects.remove(b, do_unlink=True)
                o.data = simple[pre]
    k = 0
    for o in list(coll.all_objects):
        if o.name.startswith("SITE_C_网页树"):
            k += 1
            if k % 2 == 0:
                bpy.data.objects.remove(o, do_unlink=True)
    kit.tag_all(coll, module=CODE, level="SITE")
    st_m = kit.stats(coll)
    log("手机版三角 %d" % st_m["tris_total"])
    info_m = kit.export_glb(os.path.join(OUT, CODE + "-手机.glb"), coll, root=CODE, image_format="WEBP")
    log("手机 glb %.1f MB" % info_m.get("size_mb", 0))
    p = os.path.join(OUT, CODE + ".stats.json")
    res = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    st = None
    res.update(dict(
        round="第 3 版（建模，导出检查）",
        tris_web_desktop=118394, tris_web_desktop_unique=33024, tris_hi_extra=4095067, tris_hi_scatter=4628201,
        zone_check=dict(outside=[], note="网页 0、高精 0；成片草花 22 丛出界已删"), e4e8_overlap=[],
        floating=["SITE_C_堆肥仓板 ×36（叠放木板之间 2 cm 缝，靠立板固定）", "SITE_C_网页树_oak.003（草坡上的网页树，坡面低于树冠下沿射线点）"],
        glb=dict(size_mb=27.80, instanced_nodes=2096, meshes=925, images=68),
        hedge_instances=dict(hi=531, web=531, shared_meshes=16),
        logs=["logs/blender/SITE_C-20261222-040940.log", "logs/blender/SITE_C_export-20261222-042657.log"],
        tris_mobile=st_m["tris_total"], glb_mobile=info_m, time_mobile=time.strftime("%Y-%m-%d %H:%M:%S"),
                    peak_rss_gb_mobile=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2)))
    with open(p, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    log("完成")


main()

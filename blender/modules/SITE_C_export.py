# -*- coding: utf-8 -*-
"""
SITE_C_export.py —— SITE_C 第二步：打开建模存好的 SITE_C.blend，补标签、做网页集合的统计和检查、
存回 .blend，导出网页桌面版和手机版 glb，写 SITE_C.stats.json。
（机器忙时一次跑完建模+检查+两次导出会超过 run_blender 的 9 分钟，所以拆成两步。）
跑法：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/SITE_C_export.py"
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
TEX = os.path.join(OUT, "SITE_C_tex")
T0 = time.time()


def log(s):
    print("[SITE_C_export %5.1fs] %s rss=%.2fGB" % (time.time() - T0, s,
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
    coll_hi = bpy.data.collections[CODE + "_高精"]
    coll_sc = bpy.data.collections[CODE + "_高精_成片草花"]
    cff = bpy.data.collections.get(CODE + "_高精_萤火虫")
    # 楼梯竖栏杆插在斜梁里（射线从梁里往下打，判成悬空），补 float_ok
    n = 0
    for o in coll.all_objects:
        if o.name.startswith("SITE_C_树屋楼梯栏杆"):
            kit.tag(o, float_ok=True)
            n += 1
    log("楼梯竖栏杆补 float_ok %d 根" % n)
    st = kit.stats(coll)
    zc = kit.zone_check(coll, CODE)
    fl = kit.floating_check(coll)
    st_hi = kit.stats(coll_hi)
    st_sc = kit.stats(coll_sc)
    st_ff = kit.stats(cff) if cff else {}
    log("网页三角 %d（去重 %d）；越界 %d；悬空 %d；高精 %d；成片草花 %d" % (
        st["tris_total"], st["tris_unique"], len(zc["outside"]), len(fl), st_hi["tris_total"], st_sc["tris_total"]))
    for o in fl[:40]:
        log("  悬空：%s" % o)
    kit.save_blend(os.path.join(OUT, CODE + ".blend"))
    log("存回 .blend")
    info = kit.export_glb(os.path.join(OUT, CODE + ".glb"), coll, root=CODE, image_format="WEBP")
    log("桌面 glb %.1f MB" % info.get("size_mb", 0))
    # 手机版（照 SITE_C.py 主流程同一套删减）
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
    texs = {f: round(os.path.getsize(os.path.join(TEX, f)) / 1e6, 3) for f in sorted(os.listdir(TEX)) if f.endswith(".png")}
    res = dict(code=CODE, time=time.strftime("%Y-%m-%d %H:%M:%S"),
               tris_web_desktop=st["tris_total"], tris_web_desktop_unique=st["tris_unique"],
               tris_mobile=st_m["tris_total"], tris_hi_extra=st_hi["tris_total"], tris_hi_scatter=st_sc["tris_total"],
               tris_hi_fireflies=st_ff.get("tris_total"), budget=dict(desktop=120000, mobile=34800),
               materials=st["materials"], n_materials=st["n_materials"], n_images=st["n_images"], lights=st["lights"],
               placeholders=st["placeholders"] + st_hi["placeholders"] + st_sc["placeholders"],
               zone_check=zc, floating=fl, own_textures_mb=texs, glb=info, glb_mobile=info_m,
               blend=os.path.join(OUT, CODE + ".blend"), warnings=list(kit.WARNINGS),
               unique_meshes_hi=len({o.data.name for o in coll_hi.all_objects if o.type == "MESH"}),
               unique_meshes_scatter=len({o.data.name for o in coll_sc.all_objects if o.type == "MESH"}),
               objects_hi=len(coll_hi.all_objects), objects_scatter=len(coll_sc.all_objects),
               note="高精集合越界、成片草花越界（22 丛已删）、压 地块的结果见建模日志 logs/blender/SITE_C-20261222-040940.log",
               peak_rss_gb_export=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2))
    with open(os.path.join(OUT, CODE + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    log("完成：桌面 %d、手机 %d、越界 %d、悬空 %d、替身 %d" % (st["tris_total"], st_m["tris_total"], len(zc["outside"]),
                                                  len(fl), len(res["placeholders"])))


main()

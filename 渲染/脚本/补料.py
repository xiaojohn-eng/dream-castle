# -*- coding: utf-8 -*-
"""补料.py —— 泼溅训练补料：开 泼溅图2.py 建好的 scene.blend（同场景、同相机、同光、同白平衡），三种活：
  --dense  points_dense.npy：按面积撒点，再给每个细件（物体名含 fine_words）各加 ≥3000 点；总数 ≤ max_points；
           坐标 = 世界坐标 − offset（同 points.npy），另加 2 万个 40 m 远的天空球点（同 points.npy 做法）。
  --close  近景补拍：照 spec["close"] 的几组目标出图，编号接在 transforms.json 的 frames 后面；机位离目标 0.8–1.8 m，
           相机到目标的连线上先碰到别的东西、或机位 0.3 m 内有面，就重抽；出完照常量亮度，<0.05 的重抽。
  --depth  深度：transforms.json 里每一帧同机位出 Cycles 深度通道（1 采样、不降噪），960×640 float32，单位米，
           存 scene/depth/<同名>.npy；没打到东西的像素填 0。深度是「平面深度」（沿相机光轴的 z 距离），脚本会抽几点
           用射线比一次，写进 depth/说明.json。
    CASTLE_ROOT=<项目根> blender -b --factory-startup -t 4 --python 补料.py -- --spec <泼溅单.json> --dense|--close|--depth
"""
import json
import math
import os
import random
import sys
import time

sys.stdout.reconfigure(line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
import render_preset  # noqa: E402,F401
import ggr  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
SPEC = json.load(open(argv[argv.index("--spec") + 1], encoding="utf-8"))
SCENE_DIR = os.path.join(SPEC["train_dir"], "scene")
BLEND = os.path.join(SPEC["work_dir"], "scene.blend")
TJ = os.path.join(SCENE_DIR, "transforms.json")
W, H = SPEC.get("res", [960, 640])
LENS, SENSOR = SPEC.get("lens", 20.0), 36.0
log = ggr.log


def look_at(pos, target):
    m = (Vector(target) - Vector(pos)).normalized().to_track_quat("-Z", "Y").to_matrix().to_4x4()
    m.translation = Vector(pos)
    return m


def get_cam():
    sc = bpy.context.scene
    cam = sc.objects.get("训练相机")
    if cam is None:
        cd = bpy.data.cameras.new("训练相机")
        cam = bpy.data.objects.new("训练相机", cd)
        sc.collection.objects.link(cam)
    cam.data.lens = LENS
    cam.data.sensor_width = SENSOR
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start = 0.05
    cam.data.clip_end = 500
    cam.data.dof.use_dof = False
    sc.camera = cam
    return cam


def scene_tris(objs=None, box=None):
    """看得见的网格三角（numpy）：V(n,3)、T(m,3)、每个三角属于哪个物体。"""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    Vs, Ts, owner, names, nv = [], [], [], [], 0
    for o in (objs or bpy.context.scene.objects):
        if o.type != "MESH" or o.hide_render:
            continue
        if box:
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            if max(v.x for v in bb) < box[0] or min(v.x for v in bb) > box[1] or max(v.y for v in bb) < box[2] or min(v.y for v in bb) > box[3]:
                continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        if me.loop_triangles:
            co = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            mw = np.array(o.matrix_world)
            co = co @ mw[:3, :3].T + mw[:3, 3]
            tri = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
            me.loop_triangles.foreach_get("vertices", tri)
            Vs.append(co)
            Ts.append(tri.reshape(-1, 3) + nv)
            owner.append(np.full(len(me.loop_triangles), len(names)))
            names.append(o.name)
            nv += len(co)
        ev.to_mesh_clear()
    return np.concatenate(Vs), np.concatenate(Ts), np.concatenate(owner), names


def sample_on(V, T, n, rng):
    import numpy as np
    A = V[T]
    a = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) / 2
    if a.sum() <= 0 or n <= 0:
        return np.zeros((0, 3))
    idx = rng.choice(len(T), size=n, p=a / a.sum())
    u, v = rng.random(n), rng.random(n)
    f = u + v > 1
    u[f], v[f] = 1 - u[f], 1 - v[f]
    t = A[idx]
    return t[:, 0] + (t[:, 1] - t[:, 0]) * u[:, None] + (t[:, 2] - t[:, 0]) * v[:, None]


def do_dense():
    import numpy as np
    bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
    tj = json.load(open(TJ, encoding="utf-8"))
    C = np.array(tj["offset"])
    R = SPEC.get("points_radius", 10.0)
    box = (C[0] - R, C[0] + R, C[1] - R, C[1] + R)
    V, T, own, names = scene_tris(box=box)
    cen = V[T].mean(1)
    keep = (np.hypot(cen[:, 0] - C[0], cen[:, 1] - C[1]) < R) & (cen[:, 2] < SPEC.get("points_zmax", 16.5))
    T, own = T[keep], own[keep]
    rng = np.random.default_rng(1)
    words = SPEC.get("fine_words", [])
    fine = [i for i, nm in enumerate(names) if words and any(w in nm for w in words)]
    per = SPEC.get("fine_min", 3000)
    mx = SPEC.get("max_points", 450000)
    sky = 20000
    n_fine = per * len(fine)
    if n_fine > mx - sky - 100000:                 # 细件太多就按比例压每件点数，底点至少留 10 万
        per = max(1, (mx - sky - 100000) // max(1, len(fine)))
        n_fine = per * len(fine)
    n_base = mx - sky - n_fine
    P = [sample_on(V, T, n_base, rng)]
    got = {}
    for i in fine:
        m = own == i
        if m.any():
            P.append(sample_on(V, T[m], per, rng))
            got[names[i]] = per
    s = rng.normal(size=(sky, 3))
    s /= np.linalg.norm(s, axis=1, keepdims=True)
    s[:, 2] = np.abs(s[:, 2])
    P = np.concatenate([np.concatenate(P) - C, s * 40.0]).astype(np.float32)
    out = os.path.join(SCENE_DIR, "points_dense.npy")
    np.save(out + ".tmp.npy", P)
    os.replace(out + ".tmp.npy", out)
    info = {"总点数": int(len(P)), "按面积": int(n_base), "细件": len(got), "每件": per, "天空球": sky,
            "细件名": sorted(got)[:200], "坐标": "世界坐标 − offset（同 points.npy）", "offset": tj["offset"]}
    json.dump(info, open(os.path.join(SCENE_DIR, "points_dense_说明.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("加密点：%s" % {k: v for k, v in info.items() if k != "细件名"})


def setup_render():
    sc = bpy.context.scene
    kw = {k: SPEC[k] for k in ("exposure", "wb") if k in SPEC}
    ggr.preset(SPEC.get("preset", "interior"), res=(W, H), time_limit=0, post=False,
               max_samples=SPEC.get("samples", 16), threshold=0.05, **kw)
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 95
    sc.render.use_motion_blur = False
    for img in bpy.data.images:                    # 同 泼溅图2.py：贴图缩到 1024
        if img.is_float or img.source != "FILE" or not img.size[0]:
            continue
        w, h = img.size
        if max(w, h) > 1024:
            k = 1024 / max(w, h)
            img.scale(max(1, int(w * k)), max(1, int(h * k)))


def mean_lum(path):
    import numpy as np
    im = bpy.data.images.load(path, check_existing=False)
    px = np.empty(len(im.pixels), dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return float(px.reshape(-1, 4)[:, :3].mean())


def do_close():
    import numpy as np
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
    tj = json.load(open(TJ, encoding="utf-8"))
    C = Vector(tj["offset"])
    p = SPEC["poses"]
    wb = p["walk_box"]
    V, T, own, names = scene_tris(box=(wb[0] - 3, wb[2] + 3, wb[1] - 3, wb[3] + 3))
    bvh = BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)
    rng = random.Random(20261223)
    frames = tj["frames"]
    start = len(frames)
    new = []
    for g in SPEC["close"]:
        idx = [i for i, nm in enumerate(names) if any(w in nm for w in g["words"])]
        m = np.isin(own, idx)
        tgts = sample_on(V, T[m], 4000, np.random.default_rng(len(new) + 7))
        n_ok, tries = 0, 0
        while n_ok < g["n"] and tries < g["n"] * 400:
            tries += 1
            t = Vector(tgts[rng.randrange(len(tgts))])
            d = rng.uniform(0.8, 1.8)
            if g.get("pitch"):                     # 仰视：相机在目标下方
                pit = math.radians(rng.uniform(*g["pitch"]))
                az = rng.uniform(0, 2 * math.pi)
                pos = t - Vector((math.cos(az) * math.cos(pit), math.sin(az) * math.cos(pit), math.sin(pit))) * d
            else:
                z = rng.uniform(*g["eye_z"]) if g.get("eye_z") else t.z + rng.uniform(-0.3, 0.3)
                az = rng.uniform(0, 2 * math.pi)
                h = math.sqrt(max(0.0, d * d - (z - t.z) ** 2))
                pos = Vector((t.x + h * math.cos(az), t.y + h * math.sin(az), z))
            if not (wb[0] - 0.4 <= pos.x <= wb[2] + 0.4 and wb[1] - 0.4 <= pos.y <= wb[3] + 0.4):
                continue
            if any(x0 <= pos.x <= x1 and y0 <= pos.y <= y1 for x0, y0, x1, y1 in g.get("exclude", [])):
                continue
            if not in_room(pos, bvh):              # 眼高出楼面—顶棚区间、在别的楼层或屋顶上，重抽
                continue
            dv = t - pos
            hit = bvh.ray_cast(pos, dv.normalized(), dv.length - 0.03)
            if hit[0] is not None:                 # 挡前
                continue
            if bvh.find_nearest(pos, 0.3)[0] is not None:   # 贴脸
                continue
            new.append((g["name"], look_at(pos, t)))
            n_ok += 1
        log("近景 %s：要 %d，得 %d，抽 %d 次" % (g["name"], g["n"], n_ok, tries))
    cam = get_cam()
    setup_render()
    lums = []
    for k, (gname, m) in enumerate(new):
        i = start + k
        fn = "images/%04d.jpg" % i
        out = os.path.join(SCENE_DIR, fn)
        cam.matrix_world = m
        bpy.context.scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        lum = mean_lum(out)
        m2 = m.copy()
        m2.translation = m.translation - C
        frames.append({"file_path": fn, "transform_matrix": [list(r) for r in m2], "world_matrix": [list(r) for r in m],
                       "mean_lum": round(lum, 3), "kind": "近景_" + gname})
        lums.append(lum)
    tj["frames"] = frames
    tj["近景说明"] = "补拍：%d–%d 是近景（kind=近景_*），同镜头 20 mm、960×640、同光同白平衡，机位离目标 0.8–1.8 m" % (start, start + len(new) - 1)
    json.dump(tj, open(TJ + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(TJ + ".tmp", TJ)
    log("近景出完 %d 张，平均亮度 %.3f，最暗 %.3f" % (len(new), sum(lums) / max(1, len(lums)), min(lums) if lums else 0))


def in_room(pos, bvh):
    """（训练单查出孩子房近景 13 张机位在一楼或屋顶上）：机位要在本间楼面和顶棚之间。
    ① z 在 SPEC["z_range"] 里（没写就取 楼面 floor_z +0.6 到 +3.2）；
    ② 往下 6 m 内先碰到的面不低于 楼面 −0.2（碰到的是一楼地面就是在楼板下面）；
    ③ 往上 6 m 内要碰到顶棚（碰不到就是在屋顶上面）。"""
    fz = SPEC["poses"].get("floor_z", 0.0)
    lo, hi = SPEC.get("z_range") or [fz + 0.6, fz + 3.2]
    if not (lo <= pos.z <= hi):
        return False
    dn = bvh.ray_cast(pos, Vector((0, 0, -1)), 6.0)
    if dn[0] is None or dn[0].z < fz - 0.2:
        return False
    return bvh.ray_cast(pos, Vector((0, 0, 1)), 6.0)[0] is not None


def pick_pose(g, tgts, wb, bvh, rng):
    """照 do_close 同一套规矩抽一个近景机位（出走动框、挡前、贴脸都重抽）；抽 400 次不成返回 None。"""
    for _ in range(400):
        t = Vector(tgts[rng.randrange(len(tgts))])
        d = rng.uniform(0.8, 1.8)
        if g.get("pitch"):
            pit = math.radians(rng.uniform(*g["pitch"]))
            az = rng.uniform(0, 2 * math.pi)
            pos = t - Vector((math.cos(az) * math.cos(pit), math.sin(az) * math.cos(pit), math.sin(pit))) * d
        else:
            z = rng.uniform(*g["eye_z"]) if g.get("eye_z") else t.z + rng.uniform(-0.3, 0.3)
            az = rng.uniform(0, 2 * math.pi)
            h = math.sqrt(max(0.0, d * d - (z - t.z) ** 2))
            pos = Vector((t.x + h * math.cos(az), t.y + h * math.sin(az), z))
        if not (wb[0] - 0.4 <= pos.x <= wb[2] + 0.4 and wb[1] - 0.4 <= pos.y <= wb[3] + 0.4):
            continue
        if any(x0 <= pos.x <= x1 and y0 <= pos.y <= y1 for x0, y0, x1, y1 in g.get("exclude", [])):
            continue
        if not in_room(pos, bvh):
            continue
        dv = t - pos
        if bvh.ray_cast(pos, dv.normalized(), dv.length - 0.03)[0] is not None:
            continue
        if bvh.find_nearest(pos, 0.3)[0] is not None:
            continue
        return look_at(pos, t)
    return None


def do_fix_dark():
    """近景里平均亮度 <0.05 的帧（机位落进封闭夹层、全黑）同组重抽、同名重出，直到 ≥0.05；改写 transforms.json 那一帧。"""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
    tj = json.load(open(TJ, encoding="utf-8"))
    C = Vector(tj["offset"])
    wb = SPEC["poses"]["walk_box"]
    dark = [i for i, f in enumerate(tj["frames"]) if str(f.get("kind", "")).startswith("近景_") and f.get("mean_lum", 1) < 0.05]
    if not dark:
        log("近景没有偏暗帧")
        return
    V, T, own, names = scene_tris(box=(wb[0] - 3, wb[2] + 3, wb[1] - 3, wb[3] + 3))
    bvh = BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)
    cam = get_cam()
    setup_render()
    rng = random.Random(20261224)
    done = []
    for i in dark:
        f = tj["frames"][i]
        g = [x for x in SPEC["close"] if "近景_" + x["name"] == f["kind"]][0]
        idx = [k for k, nm in enumerate(names) if any(w in nm for w in g["words"])]
        tgts = sample_on(V, T[np.isin(own, idx)], 4000, np.random.default_rng(1000 + i))
        out = os.path.join(SCENE_DIR, f["file_path"])
        lum, m = 0.0, None
        for _ in range(30):
            m = pick_pose(g, tgts, wb, bvh, rng)
            if m is None:
                continue
            cam.matrix_world = m
            bpy.context.scene.render.filepath = out
            bpy.ops.render.render(write_still=True)
            lum = mean_lum(out)
            if lum >= 0.05:
                break
        if lum < 0.05 or m is None:
            raise RuntimeError("近景 %s 重抽 30 次仍偏暗" % f["file_path"])
        m2 = m.copy()
        m2.translation = m.translation - C
        f.update({"transform_matrix": [list(r) for r in m2], "world_matrix": [list(r) for r in m],
                  "mean_lum": round(lum, 3), "补抽": "原机位全黑（亮度 0），同组重抽"})
        done.append((f["file_path"], round(lum, 3)))
    json.dump(tj, open(TJ + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(TJ + ".tmp", TJ)
    log("近景偏暗重抽 %d 张：%s" % (len(done), done))


def do_redo(stems):
    """按名单重拍近景（机位 z 出界那几张）。同名覆盖前，旧图、旧深度挪进 <间>/_存档_z出界/，
    旧机位存 _存档_z出界/旧机位.json；新机位走 pick_pose（含 in_room 楼面顶棚核），亮度 <0.05 再抽；改写 transforms.json 那几帧。"""
    import shutil
    import numpy as np
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
    tj = json.load(open(TJ, encoding="utf-8"))
    C = Vector(tj["offset"])
    wb = SPEC["poses"]["walk_box"]
    fz = SPEC["poses"].get("floor_z", 0.0)
    lo, hi = SPEC.get("z_range") or [fz + 0.6, fz + 3.2]
    arch = os.path.join(os.path.dirname(SCENE_DIR), "_存档_z出界")
    os.makedirs(os.path.join(arch, "images"), exist_ok=True)
    os.makedirs(os.path.join(arch, "depth"), exist_ok=True)
    V, T, own, names = scene_tris(box=(wb[0] - 3, wb[2] + 3, wb[1] - 3, wb[3] + 3))
    bvh = BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)
    cam = get_cam()
    setup_render()
    rng = random.Random(20261225)
    old_p = os.path.join(arch, "旧机位.json")
    old = json.load(open(old_p, encoding="utf-8")) if os.path.exists(old_p) else {}
    done = []
    for i, f in enumerate(tj["frames"]):
        stem = os.path.splitext(os.path.basename(f["file_path"]))[0]
        if stem not in stems:
            continue
        if stem not in old:                          # 只存第一次的旧件，重跑不盖存档
            old[stem] = {k: f.get(k) for k in ("file_path", "kind", "world_matrix", "transform_matrix", "mean_lum")}
            for src, sub in ((os.path.join(SCENE_DIR, f["file_path"]), "images"),
                             (os.path.join(SCENE_DIR, "depth", stem + ".npy"), "depth")):
                if os.path.exists(src):
                    shutil.move(src, os.path.join(arch, sub, os.path.basename(src)))
            json.dump(old, open(old_p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            os.replace(old_p + ".tmp", old_p)
        g = [x for x in SPEC["close"] if "近景_" + x["name"] == f["kind"]][0]
        idx = [k for k, nm in enumerate(names) if any(w in nm for w in g["words"])]
        tgts = sample_on(V, T[np.isin(own, idx)], 4000, np.random.default_rng(2000 + i))
        tgts = tgts[(tgts[:, 2] > lo - 1.5) & (tgts[:, 2] < hi + 1.5)]     # 一楼、塔楼的窗不当目标
        out = os.path.join(SCENE_DIR, f["file_path"])
        lum, m = 0.0, None
        for _ in range(30):
            m = pick_pose(g, tgts, wb, bvh, rng)
            if m is None:
                continue
            cam.matrix_world = m
            bpy.context.scene.render.filepath = out
            bpy.ops.render.render(write_still=True)
            lum = mean_lum(out)
            if lum >= 0.05:
                break
        if lum < 0.05 or m is None:
            raise RuntimeError("近景 %s 重拍 30 次没成" % f["file_path"])
        m2 = m.copy()
        m2.translation = m.translation - C
        z0 = old[stem]["world_matrix"][2][3]
        f.update({"transform_matrix": [list(r) for r in m2], "world_matrix": [list(r) for r in m],
                  "mean_lum": round(lum, 3),
                  "重拍": "原机位 z %.2f 出了 %.1f–%.1f，按楼面顶棚限高重拍；旧件在 ../_存档_z出界/" % (z0, lo, hi)})
        done.append((stem, round(z0, 2), round(m.translation.z, 2), round(lum, 3)))
    json.dump(tj, open(TJ + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(TJ + ".tmp", TJ)
    log("近景重拍 %d 张（帧, 旧 z, 新 z, 亮度）：%s" % (len(done), done))
    if len(done) != len(stems):
        raise RuntimeError("名单 %d 张，重拍 %d 张" % (len(stems), len(done)))


def do_depth():
    """深度：合成节点组把渲染层 Depth 接到「组输出」，出图存 32 位 EXR，再读回 float 存 npy。
    第一版从「Viewer Node」读：5.3 后台不更新 Viewer，读到 256×256 的默认图，报错退出，作废。
    --test N：只出前 N 帧，存 depth_试/，不改 transforms.json。"""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
    tj = json.load(open(TJ, encoding="utf-8"))
    frames = tj["frames"][:TEST] if TEST else tj["frames"]
    if REDO:                                         # --redo：只出名单里那几帧的深度，覆盖同名 npy
        frames = [f for f in tj["frames"] if os.path.splitext(os.path.basename(f["file_path"]))[0] in REDO]
    ddir = os.path.join(SCENE_DIR, "depth_试" if TEST else "depth")
    sc = bpy.context.scene
    cam = get_cam()
    ggr.preset(SPEC.get("preset", "interior"), res=(W, H), time_limit=0, post=False, max_samples=1, threshold=0.0)
    sc.cycles.use_denoising = False
    sc.cycles.pixel_filter_type = "BOX"
    sc.cycles.filter_width = 0.01
    sc.render.use_persistent_data = True
    vl = sc.view_layers[0]
    vl.use_pass_z = True
    try:                                             # 存 EXR 本来不套显示变换，这里再归零一次
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.0
        sc.view_settings.gamma = 1.0
    except Exception as e:  # noqa: BLE001
        log("色彩管理没改成：%s" % e)
    ng = bpy.data.node_groups.new("深度合成2", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Depth"], go.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True
    ims = sc.render.image_settings
    ims.file_format = "OPEN_EXR"
    ims.color_depth = "32"
    os.makedirs(ddir, exist_ok=True)
    tmp = os.path.join(SPEC["work_dir"], "深度临时.exr")
    t0 = time.time()
    chk = None
    for k, f in enumerate(frames):
        cam.matrix_world = Matrix(f["world_matrix"])
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(tmp, check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        if tuple(img.size) != (W, H):
            raise RuntimeError("深度 EXR 尺寸 %s 不是 %dx%d" % (tuple(img.size), W, H))
        px = np.empty(W * H * img.channels, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        dep = np.flipud(px.reshape(H, W, -1)[:, :, 0]).astype(np.float32)   # Blender 图从下往上存，翻成从上往下
        dep[(dep > 1.0e4) | ~np.isfinite(dep)] = 0.0
        name = os.path.splitext(os.path.basename(f["file_path"]))[0]
        np.save(os.path.join(ddir, name + ".npy"), dep)
        if chk is None:                              # 抽 9 个像素和射线比：平面深度还是直线距离
            o0 = Matrix(f["world_matrix"]).translation
            V, T, own, names = scene_tris(box=(o0.x - 25, o0.x + 25, o0.y - 25, o0.y + 25))
            bvh = BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)
            M = Matrix(f["world_matrix"])
            o = M.translation
            fl = LENS / SENSOR * W
            rows = []
            for u in (60, W // 2, W - 60):
                for v in (60, H // 2, H - 60):
                    dcam = Vector(((u + 0.5 - W / 2) / fl, -(v + 0.5 - H / 2) / fl, -1.0))
                    dw = (M.to_3x3() @ dcam).normalized()
                    hit = bvh.ray_cast(o, dw, 200.0)
                    if hit[0] is None or dep[v, u] == 0:
                        continue
                    euclid = hit[3]
                    planar = euclid * (1.0 / dcam.length)
                    rows.append({"像素": [u, v], "深度图": round(float(dep[v, u]), 3), "直线": round(euclid, 3), "平面": round(planar, 3)})
            chk = rows
            n_pl = sum(abs(r["深度图"] - r["平面"]) <= 0.01 * r["平面"] + 0.005 for r in rows)
            n_eu = sum(abs(r["深度图"] - r["直线"]) <= 0.01 * r["直线"] + 0.005 for r in rows)
            if max(n_pl, n_eu) < max(2, len(rows) // 2):
                raise RuntimeError("深度和射线对不上（平面合 %d、直线合 %d / %d）：%s" % (n_pl, n_eu, len(rows), rows))
            kind = "平面深度（沿相机光轴的 z 距离）" if n_pl >= n_eu else "到相机的直线距离"
            log("深度首帧抽查：平面合 %d、直线合 %d / %d 点 → %s" % (n_pl, n_eu, len(rows), kind))
    if REDO:                                         # 说明.json 其余不动，加一条重拍记录
        sp = os.path.join(ddir, "说明.json")
        info = json.load(open(sp, encoding="utf-8"))
        info.setdefault("重拍", []).append({"帧": sorted(REDO), "张数": len(frames), "深度": kind, "抽查": chk,
                                           "时刻": time.strftime("%Y-%m-%d %H:%M:%S")})
        json.dump(info, open(sp + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(sp + ".tmp", sp)
        log("重拍帧深度出完 %d 帧，%s" % (len(frames), kind))
        return
    info = {"深度": kind, "单位": "米", "形状": [H, W], "dtype": "float32", "行序": "第 0 行是图的最上一行（同 JPG）",
            "空像素": "没打到东西填 0", "采样": "Cycles 1 采样、不降噪、像素滤波 BOX 0.01", "帧数": len(frames),
            "抽查": chk, "秒": round(time.time() - t0, 1)}
    json.dump(info, open(os.path.join(ddir, "说明.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not TEST:
        tj["depth_说明"] = "depth/<同名>.npy：%s，米，float32，空像素 0；详见 depth/说明.json" % kind
        json.dump(tj, open(TJ + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(TJ + ".tmp", TJ)
    log("深度出完 %d 帧，%s，%.1f 秒；存 %s" % (len(frames), kind, time.time() - t0, ddir))


TEST = int(argv[argv.index("--test") + 1]) if "--test" in argv else 0
REDO = set(argv[argv.index("--redo") + 1].split(",")) if "--redo" in argv else set()
rc = 0
try:
    if "--dense" in argv:
        do_dense()
    if "--close" in argv:
        do_close()
    if "--fix-dark" in argv:
        do_fix_dark()
    if REDO:
        do_redo(REDO)
    if "--depth" in argv:
        do_depth()
except Exception as e:  # noqa: BLE001
    import traceback
    print(traceback.format_exc(), flush=True)
    rc = 1
os._exit(rc)

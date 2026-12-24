# -*- coding: utf-8 -*-
"""
splat_views.py（第 2 版：照材质表换、白平衡 3600、位姿避家具和贴脸、太暗的图换备用位姿重出）—— 泼溅训练图（CPU 槽，CASTLE_RENDER_DEVICE=CPU，≤4 GB）。照 00-设计/研究/技术路线 的管线：
相机位姿直接从 Blender 导出 transforms.json（不用 COLMAP），网格表面按面积撒初始点 points.npy，Cycles 16 采样 + 降噪出 960×640。

  # 建场景（载块、加小样水池、算位姿、撒点、存 scene.blend）并出第 0 版
  python3 "ROOT/blender/run_blender.py" --timeout 2400 "ROOT/渲染/脚本/splat_views.py" -- --spec <spec.json> --build --from 0 --to 40
  # 之后每批 ≤50 张（断点续跑：已有的图跳过）
  python3 "ROOT/blender/run_blender.py" --timeout 2400 "ROOT/渲染/脚本/splat_views.py" -- --spec <spec.json> --from 40 --to 80

spec：id, blocks, hdri, preset(interior|exterior_day), center[x,y,z]（训练坐标原点，trainer 把 >20 m 的点拉近，所以要平移到原点附近）,
      n_views, res[w,h], lens, samples, train_dir（训练数据写 train_dir/scene/）, work_dir（存 scene.blend、日志）,
      poses: {mode: ring|box, ...}, water_basin（可选）, points_radius, points_zmax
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
import render_preset  # noqa: E402,F401  先载本目录的（Linux 用 OptiX），再 import ggr
import ggr  # noqa: E402
import 换材质  # noqa: E402  照材质替换表换（暗房_透影、室内石砖）

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None, conv=str):
    return conv(argv[argv.index(name) + 1]) if name in argv else default


SPEC = json.load(open(arg("--spec"), encoding="utf-8"))
SCENE_DIR = os.path.join(SPEC["train_dir"], "scene")
IMG_DIR = os.path.join(SCENE_DIR, "images")
BLEND = os.path.join(SPEC["work_dir"], "scene.blend")
W, H = SPEC.get("res", [960, 640])
LENS, SENSOR = SPEC.get("lens", 20.0), 36.0
C = Vector(SPEC.get("center", [0, 0, 0]))
log = ggr.log


def look_at(pos, target):
    pos, target = Vector(pos), Vector(target)
    m = (target - pos).normalized().to_track_quat("-Z", "Y").to_matrix().to_4x4()
    m.translation = pos
    return m


# ----------------------------------------------------------------------------- 位姿
def poses_ring(p, rnd):
    """中庭：人站在楼梯外的一圈（半径 r_walk），也有一部分站在楼梯踏步上；看楼梯和水池。"""
    cx, cy = p["center"]
    out = []
    a0, a1 = p["ang"]
    while len(out) < SPEC["n_views"]:
        if rnd.random() < p.get("on_stair", 0.2):
            ang = rnd.uniform(p["stair_ang"][0], p["stair_ang"][0] + 10.0 * p.get("stair_treads", 12))
            r = rnd.uniform(*p["stair_r"])
            n = int((ang - p["stair_ang"][0]) / 10.0)
            z = p["floor_z"] + n * p.get("riser", 0.16) + rnd.uniform(1.4, 1.65)
        else:
            ang = rnd.uniform(a0, a1)
            r = rnd.uniform(*p["r_walk"])
            z = p["floor_z"] + rnd.uniform(*p["eye"])
        pos = Vector((cx + r * math.cos(math.radians(ang)), cy + r * math.sin(math.radians(ang)), z))
        if any((Vector((pos.x, pos.y)) - Vector(b["c"])).length < b["r"] for b in p.get("avoid", [])):
            continue
        for _ in range(60):
            u = rnd.random()
            if u < p.get("look_stair", 0.6):
                ta = math.radians(rnd.uniform(*p["stair_look_ang"]))
                tr = rnd.uniform(1.0, p["stair_r"][1])
                t = Vector((cx + tr * math.cos(ta), cy + tr * math.sin(ta), p["floor_z"] + rnd.uniform(0.0, 3.2)))
            elif u < p.get("look_stair", 0.6) + p.get("look_water", 0.25) and SPEC.get("water_basin"):
                wb = SPEC["water_basin"]
                t = Vector((wb["center"][0] + rnd.uniform(-wb["rx"], wb["rx"]),
                            wb["center"][1] + rnd.uniform(-wb["ry"], wb["ry"]), wb["water_z"]))
            else:
                ta = math.radians(rnd.uniform(0, 360))
                tr = rnd.uniform(0, 6.0)
                t = Vector((cx + tr * math.cos(ta), cy + tr * math.sin(ta), p["floor_z"] + rnd.uniform(0.0, 6.0)))
            if (t - pos).length > 1.3:
                break
        out.append(look_at(pos, t))
    return out


BVH = None
REJECT = {"exclude": 0, "front": 0, "up": 0, "near": 0}


def pose_ok(pos, tgt, p):
    """扣掉 exclude 平面框（楼阁、博古架…）；往前 1 m 内碰到东西（贴脸）、头顶 0.6 m 内有东西（在柜里、楼阁下）、0.3 m 内有面，都不要。"""
    for x0, y0, x1, y1 in p.get("exclude", []):
        if x0 <= pos.x <= x1 and y0 <= pos.y <= y1:
            REJECT["exclude"] += 1
            return False
    if BVH is None:
        return True
    if BVH.ray_cast(pos, (tgt - pos).normalized(), 1.0)[0] is not None:
        REJECT["front"] += 1
        return False
    if BVH.ray_cast(pos, Vector((0, 0, 1)), 0.6)[0] is not None:
        REJECT["up"] += 1
        return False
    if BVH.find_nearest(pos, 0.3)[0] is not None:
        REJECT["near"] += 1
        return False
    return True


def poses_box(p, rnd, n=None):
    """一般房间：walk_box 里随机站，人眼高 eye，看 1.6 m 外的随机点；加 pose_ok 过滤。"""
    x0, y0, x1, y1 = p["walk_box"]
    out = []
    n = n or SPEC["n_views"]
    tries = 0
    while len(out) < n and tries < n * 200:
        tries += 1
        pos = Vector((rnd.uniform(x0, x1), rnd.uniform(y0, y1), p["floor_z"] + rnd.uniform(*p["eye"])))
        for _ in range(60):
            t = Vector((rnd.uniform(x0 - 1, x1 + 1), rnd.uniform(y0 - 1, y1 + 1), p["floor_z"] + rnd.uniform(0.2, 2.6)))
            if (t - pos).length > 1.6:
                break
        if pose_ok(pos, t, p):
            out.append(look_at(pos, t))
    log("位姿：要 %d 个，抽了 %d 次，拒掉 %s" % (n, tries, REJECT))
    return out


# ----------------------------------------------------------------------------- 小样水池
def water_basin(wb):
    """一小片水面：椭圆石池（池壁 rim_h 高）+ 水面（水_泳池）+ 池底。只在出图场景里加。"""
    import kit
    coll = bpy.data.collections.new("渲染_小样水池")
    bpy.context.scene.collection.children.link(coll)
    cx, cy = wb["center"]
    n = 48
    outer = [(cx + (wb["rx"] + 0.12) * math.cos(2 * math.pi * i / n), cy + (wb["ry"] + 0.12) * math.sin(2 * math.pi * i / n))
             for i in range(n)]
    inner = [(cx + wb["rx"] * math.cos(2 * math.pi * i / n), cy + wb["ry"] * math.sin(2 * math.pi * i / n))
             for i in range(n)]
    z0 = wb["floor_z"]
    kit.extrude_polygon(outer, z0, z0 + wb["rim_h"], "石灰岩_光面", name="渲染_水池_池壁", coll=coll, holes=[inner])
    kit.extrude_polygon(inner, z0, z0 + 0.03, wb.get("bottom_mat", "石灰岩_光面"), name="渲染_水池_池底", coll=coll)
    w = kit.extrude_polygon(inner, z0 + 0.03, wb["water_z"], "水_泳池", name="渲染_水池_水", coll=coll)
    return w


# ----------------------------------------------------------------------------- 初始点
def sample_points(n_total=200000, radius=10.0, zmax=16.5):
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    tris_all = []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if min((Vector((v.x, v.y)) - Vector((C.x, C.y))).length for v in bb) > radius and \
                (Vector((sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8)) - Vector((C.x, C.y))).length > radius:
            continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        me.calc_loop_triangles()
        mw = o.matrix_world
        co = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float32)
        tri = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int64)
        if len(tri):
            T = co[tri]
            cen = T.mean(1)
            keep = (np.hypot(cen[:, 0] - C.x, cen[:, 1] - C.y) < radius) & (cen[:, 2] < zmax)
            if keep.any():
                tris_all.append(T[keep])
        oe.to_mesh_clear()
    T = np.concatenate(tris_all)
    a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
    rng = np.random.default_rng(0)
    idx = rng.choice(len(T), size=n_total, p=a / a.sum())
    u, v = rng.random(n_total), rng.random(n_total)
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    t = T[idx]
    P = t[:, 0] + (t[:, 1] - t[:, 0]) * u[:, None] + (t[:, 2] - t[:, 0]) * v[:, None]
    s = rng.normal(size=(20000, 3)); s /= np.linalg.norm(s, axis=1, keepdims=True); s[:, 2] = np.abs(s[:, 2])
    P = np.concatenate([P - np.array(C[:], dtype=np.float32), s * 40.0]).astype(np.float32)
    np.save(os.path.join(SCENE_DIR, "points.npy"), P)
    log("初始点 %d（三角形 %d）" % (len(P), len(T)))
    return len(P)


# ----------------------------------------------------------------------------- 出图设置
def setup_render():
    sc = bpy.context.scene
    kw = {k: SPEC[k] for k in ("exposure", "wb") if k in SPEC}
    ggr.preset(SPEC.get("preset", "interior"), res=(W, H), time_limit=0, post=False,
               max_samples=SPEC.get("samples", 16), threshold=0.05, **kw)
    sc.render.use_persistent_data = True       # 一批内不重建场景（约 5 s/张 对 15 s/张）
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 95
    sc.render.use_motion_blur = False
    return sc


def shrink_textures(limit=1024):
    n = 0
    for img in bpy.data.images:
        if img.is_float or img.source != "FILE" or not img.size[0]:
            continue
        w, h = img.size
        if max(w, h) > limit:
            k = limit / max(w, h)
            img.scale(max(1, int(w * k)), max(1, int(h * k)))
            n += 1
    log("贴图缩到 %d：%d 张" % (limit, n))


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


def mean_lum(path):
    """出好的 JPEG 整张平均亮度（0–1，和 PIL 灰度均值同口径）。"""
    import numpy as np
    im = bpy.data.images.load(path, check_existing=False)
    px = np.empty(len(im.pixels), dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    px = px.reshape(-1, 4)[:, :3]
    return float(px.mean())


def room_bvh(p):
    """walk_box 外扩 3 m 内看得见的网格建一棵 BVH，给 pose_ok 用。"""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    x0, y0, x1, y1 = p.get("walk_box", [C.x - 8, C.y - 8, C.x + 8, C.y + 8])
    x0, y0, x1, y1 = x0 - 3, y0 - 3, x1 + 3, y1 + 3
    dg = bpy.context.evaluated_depsgraph_get()
    V, T, nv = [], [], 0
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if max(v.x for v in bb) < x0 or min(v.x for v in bb) > x1 or max(v.y for v in bb) < y0 or min(v.y for v in bb) > y1:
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
            V.append(co)
            T.append(tri.reshape(-1, 3) + nv)
            nv += len(co)
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(T).tolist(), all_triangles=True)


def do_build():
    t0 = time.time()
    ggr.new_scene()
    loaded = ggr.load_blocks(SPEC["blocks"], hide=tuple(SPEC.get("hide", ())))
    if SPEC.get("material_table"):
        换材质.apply_material_table(SPEC["material_table"], loaded)
    ggr.sky(SPEC.get("hdri", "晴天上午_柔和"))
    if SPEC.get("water_basin"):
        water_basin(SPEC["water_basin"])
    get_cam()
    setup_render()
    ggr.dress(water=False)
    os.makedirs(IMG_DIR, exist_ok=True)
    rnd = random.Random(20261222)
    p = SPEC["poses"]
    global BVH
    BVH = room_bvh(p)
    poses = poses_ring(p, rnd) if p["mode"] == "ring" else poses_box(p, rnd)
    spares = [] if p["mode"] == "ring" else poses_box(p, random.Random(7), n=max(10, SPEC["n_views"] // 4))
    json.dump([[list(r) for r in m] for m in spares], open(os.path.join(SCENE_DIR, "spares.json"), "w"))
    fl = LENS / SENSOR * W
    frames = []
    for i, m in enumerate(poses):
        m2 = m.copy()
        m2.translation = m.translation - C
        frames.append(dict(file_path="images/%04d.jpg" % i, transform_matrix=[list(r) for r in m2],
                           world_matrix=[list(r) for r in m]))
    tj = dict(camera_angle_x=2 * math.atan(SENSOR / 2 / LENS), fl_x=fl, fl_y=fl, cx=W / 2, cy=H / 2, w=W, h=H,
              offset=list(C), offset_zh="训练坐标 = Blender 世界坐标 − offset；网页放回时加 offset", frames=frames)
    with open(os.path.join(SCENE_DIR, "transforms.json"), "w", encoding="utf-8") as f:
        json.dump(tj, f, ensure_ascii=False, indent=1)
    sample_points(SPEC.get("points", 200000), SPEC.get("points_radius", 10.0), SPEC.get("points_zmax", 16.5))
    os.makedirs(SPEC["work_dir"], exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    log("场景建好 %.1f 秒，位姿 %d，存 %s" % (time.time() - t0, len(frames), BLEND))


def do_render(a, b):
    assert b - a <= 50, "每批最多 50 张"
    if not argv.count("--build"):
        bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
    cam = get_cam()
    setup_render()
    shrink_textures(1024)
    tj = json.load(open(os.path.join(SCENE_DIR, "transforms.json"), encoding="utf-8"))
    t0 = time.time()
    done = 0
    times = []
    lums = []
    replaced = 0
    sp = os.path.join(SCENE_DIR, "spares.json")
    spares = json.load(open(sp)) if os.path.exists(sp) else []
    for i in range(a, min(b, len(tj["frames"]))):
        f = tj["frames"][i]
        out = os.path.join(SCENE_DIR, f["file_path"])
        if os.path.exists(out):
            continue
        t1 = time.time()
        for k in range(4):
            cam.matrix_world = Matrix(f["world_matrix"])
            bpy.context.scene.render.filepath = out
            bpy.ops.render.render(write_still=True)
            lum = mean_lum(out)
            if lum >= SPEC.get("min_lum", 0.05) or not spares:
                break
            log("训练图 %d 太暗（%.3f），换备用位姿重出" % (i, lum))
            m = Matrix(spares.pop(0))
            m2 = m.copy()
            m2.translation = m.translation - C
            f["world_matrix"] = [list(r) for r in m]
            f["transform_matrix"] = [list(r) for r in m2]
            replaced += 1
        f["mean_lum"] = round(lum, 3)
        lums.append(lum)
        times.append(time.time() - t1)
        done += 1
        log("训练图 %d：%.1f 秒，平均亮度 %.3f" % (i, times[-1], lum))
    fp_now, fp_max = ggr.rp.footprint_gb()
    rec = {"from": a, "to": b, "rendered": done, "seconds": round(time.time() - t0, 1),
           "per_image_s": round(sum(times) / len(times), 1) if times else None,
           "footprint_max_gb": round(fp_max, 2) if fp_max else None, "device": bpy.context.scene.cycles.device,
           "mean_lum": round(sum(lums) / len(lums), 3) if lums else None, "min_lum": round(min(lums), 3) if lums else None,
           "replaced": replaced,
           "when": time.strftime("%Y-%m-%d %H:%M:%S")}
    lj = os.path.join(SPEC["work_dir"], "训练图记录.json")
    old = json.load(open(lj, encoding="utf-8")) if os.path.exists(lj) else []
    old.append(rec)
    with open(lj, "w", encoding="utf-8") as f:
        json.dump(old, f, ensure_ascii=False, indent=1)
    with open(os.path.join(SCENE_DIR, "transforms.json"), "w", encoding="utf-8") as fo:
        json.dump(tj, fo, ensure_ascii=False, indent=1)
    json.dump(spares, open(sp, "w"))
    log("本批完：%s" % rec)
    if fp_max and fp_max > 4.0:
        log("！！CPU 槽超 4 GB：%.2f GB" % fp_max)


def _glassy(m):
    b, _ = ggr.rp._principled(m)
    if b is not None and not b.inputs["Transmission Weight"].is_linked and b.inputs["Transmission Weight"].default_value > 0.5:
        return True
    return any(k in m.name for k in ("玻璃", "水", "glass", "Glass", "water"))


def do_masks(ids):
    """留出图的「玻璃和水」遮罩：工作台引擎、平光、按材质上色（玻璃和水白，别的黑），白 = 第一眼看到的是玻璃或水。
    训练脚本拿它分罩内罩外算 PSNR。几秒一张，不用 Cycles。"""
    if "--build" not in argv and "--from" not in argv:
        bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
    sc = bpy.context.scene
    cam = get_cam()
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "FLAT"
    sh.color_type = "MATERIAL"
    sh.show_shadows = False
    sh.show_cavity = False
    sh.show_object_outline = False
    sh.show_xray = False
    try:
        sc.display.render_aa = "OFF"
    except TypeError:
        pass
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.use_white_balance = False
    sc.render.use_compositing = False
    sc.render.use_motion_blur = False
    if sc.world:
        sc.world.color = (0, 0, 0)
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "BW"
    black = bpy.data.materials.new("遮罩_黑")
    black.diffuse_color = (0, 0, 0, 1)
    n_white = 0
    for m in bpy.data.materials:
        g = _glassy(m)
        m.diffuse_color = (1, 1, 1, 1) if g else (0, 0, 0, 1)
        n_white += g
    for o in sc.objects:
        if o.type == "MESH" and not o.material_slots:
            o.data.materials.append(black)
    tj = json.load(open(os.path.join(SCENE_DIR, "transforms.json"), encoding="utf-8"))
    md = os.path.join(SCENE_DIR, "masks")
    os.makedirs(md, exist_ok=True)
    for i in ids:
        if i >= len(tj["frames"]):
            continue
        cam.matrix_world = Matrix(tj["frames"][i]["world_matrix"])
        sc.render.filepath = os.path.join(md, "%04d.png" % i)
        bpy.ops.render.render(write_still=True)
    log("遮罩 %d 张（玻璃和水材质 %d 种）" % (len(ids), n_white))


if "--build" in argv:
    os.makedirs(SCENE_DIR, exist_ok=True)
    do_build()
if "--from" in argv:
    do_render(arg("--from", 0, int), arg("--to", 40, int))
if "--masks" in argv:
    do_masks([int(x) for x in arg("--masks").split(",")])

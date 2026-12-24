# -*- coding: utf-8 -*-
"""
RAIN_植物墙贴图.py —— 用素材库真植物（蕨类、竹芋、红掌叶丛、龟背竹、兰花、凤梨）密排，正投影俯拍一块 2×2 m 的
无缝植物墙贴图，给网页版植物墙用（高精版植物墙用真植物实例，不用这张图）。
产物：blender/out/RAIN_tex/植物墙_2m.jpg（1024²）
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/RAIN_植物墙贴图.py"
"""
import os
import sys
import math
import random

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy   # noqa: E402
import kit   # noqa: E402
import mat   # noqa: E402

T = 2.0      # 贴图边长（米）
OUT = os.path.join(ROOT, "blender", "out", "RAIN_tex", "植物墙_2m.jpg")

kit.reset_scene()
coll = kit.use(kit.collection("RAIN_植物墙样块"))
rng = random.Random(7)
# 底：深色无纺布种植毡
bg = kit.box((T * 1.6, T * 1.6, 0.02), (T / 2, T / 2, -0.02), mat=mat.paint("#1E2618", 0.95), name="种植毡", anchor="bottom")
# 周期泊松点（环绕距离），保证四边接得上
pts = []
tries = 0
while len(pts) < 34 and tries < 20000:
    tries += 1
    p = (rng.uniform(0, T), rng.uniform(0, T))
    ok = True
    for q in pts:
        dx = abs(p[0] - q[0]); dx = min(dx, T - dx)
        dy = abs(p[1] - q[1]); dy = min(dy, T - dy)
        if dx * dx + dy * dy < 0.30 * 0.30:
            ok = False
            break
    if ok:
        pts.append(p)
kinds = [("rf_fern", (0.30, 0.42)), ("rf_fern", (0.30, 0.42)), ("rf_calathea", (0.55, 0.75)),
         ("rf_anthurium", (0.45, 0.6)), ("rf_monstera", (0.30, 0.38)), ("rf_fern", (0.28, 0.4)),
         ("rf_calathea", (0.5, 0.7)), ("rf_orchid", (0.9, 1.1)), ("rf_bromeliad", (0.75, 0.95))]
n = 0
for i, p in enumerate(pts):
    aid, (s0, s1) = kinds[i % len(kinds)]
    s = rng.uniform(s0, s1)
    rot = rng.uniform(0, 360)
    z = rng.uniform(0.0, 0.12)
    for ox in (-T, 0, T):
        for oy in (-T, 0, T):
            x, y = p[0] + ox, p[1] + oy
            if -0.7 < x < T + 0.7 and -0.7 < y < T + 0.7:
                kit.place(aid, (x, y, z), rot, s)
                n += 1
print("植物实例", n, "种植点", len(pts))
kit.world("overcast")
sun = kit.light("sun", (T / 2, T / 2, 6), 3.0, 5200, rot=(25, 10, 30), name="样块太阳")
sc = bpy.context.scene
cam = kit.camera((T / 2, T / 2, 6.0), (T / 2, T / 2 + 1e-4, 0), 50)
cam.data.type = "ORTHO"
cam.data.ortho_scale = T
cam.data.clip_end = 20
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x = 1024
sc.render.resolution_y = 1024
sc.render.resolution_percentage = 100
try:
    sc.eevee.taa_render_samples = 48
    sc.eevee.use_raytracing = True
except Exception as e:   # noqa: BLE001
    print("eevee 设置", e)
sc.view_settings.view_transform = "AgX"
sc.view_settings.exposure = 0.3
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 86
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("写出", OUT, os.path.getsize(OUT))

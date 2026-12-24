# -*- coding: utf-8 -*-
"""底场景.py —— 室外底场景（说明第七节，先做①）：载一次室外各块，存成一个 .blend，室外批直接打开它。
SITE_C（2.4 万物体）追加进 SITE_A 底场景要 3–4 分钟，每个室外批都追加一遍太费；做成底场景后打开只要几秒。
  · 只载块、不换材质、不整理（连出.py 打开后照常换材质、整理、加外围地面）；
  · 旁边写 <名>.json：各块 sha、各块顶层集合和物体数（连出.py 用它做 sha 闸和物体→块对照）；
  · 存在 出图/build/底场景/，不存回 blender/out/。
  块 sha 变了要重做：连出.py 打开时比 json 里的 sha 和批单 expect_sha，不一样就退 3。
    CASTLE_ROOT=<项目根> blender -b --factory-startup -t 8 --python 底场景.py -- --blocks A,B,... --out <路径.blend>
"""
import hashlib
import json
import os
import sys
import time
import traceback

sys.stdout.reconfigure(line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import render_preset  # noqa: E402,F401
import ggr  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
BLOCKS = argv[argv.index("--blocks") + 1].split(",")
OUT = argv[argv.index("--out") + 1]
rc = 0
T0 = time.time()
try:
    def sha_all():
        out = {}
        for c in BLOCKS:
            h = hashlib.sha256()
            with open(ggr.block_path(c), "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""):
                    h.update(b)
            out[c] = h.hexdigest()[:8]
        return out
    sha = sha_all()                         # 载块前算（07:53 改：第一版载完才算，中途同步过的块会记错）
    ggr.new_scene()
    loaded = ggr.load_blocks(BLOCKS)
    after = sha_all()
    if after != sha:
        raise RuntimeError("载块期间块变了：%s，重做" % {c: (sha[c], after[c]) for c in BLOCKS if sha[c] != after[c]})
    for o in list(bpy.context.scene.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp.blend"
    bpy.ops.wm.save_as_mainfile(filepath=tmp, compress=False, relative_remap=True)
    os.replace(tmp, OUT)
    meta = {"blocks": BLOCKS, "sha": sha,
            "loaded": {k: {"collections": v.get("collections"), "objects": v.get("objects")} for k, v in loaded.items()},
            "built": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.time() - T0, 1)}
    json.dump(meta, open(os.path.splitext(OUT)[0] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("底场景存好", OUT, meta["sha"], meta["seconds"], "秒", flush=True)
except Exception as e:  # noqa: BLE001
    print(traceback.format_exc(), flush=True)
    rc = 1
os._exit(rc)

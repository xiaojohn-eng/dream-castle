# -*- coding: utf-8 -*-
"""合装：把 合装/导出/ 下的包分批交给 读回.mjs（three 0.188）读，结果一行一个 JSON 追加到 合装/导出/读回.log。
用法：nice -n 10 python3 读回全部.py [前缀...]   不给前缀就读全部 .glb
每批 30 个文件一个 node 进程（≤1.3 GB）。出错的批退出码记在日志里，本脚本最后按有没有报错退出。"""
import os
import subprocess
import sys

E = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))) + "/合装/导出/"
NODE = os.environ.get("NODE", "node")
JS = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))) + "/合装/工具/读回.mjs"
pre = tuple(sys.argv[1:]) or ("",)
files = sorted(f for f in os.listdir(E) if f.endswith(".glb") and not f.endswith(".tmp.glb") and f.startswith(pre))
bad = 0
with open(E + "读回.log", "a", encoding="utf-8") as log:
    for i in range(0, len(files), 30):
        batch = [E + f for f in files[i:i + 30]]
        p = subprocess.run(["nice", "-n", "10", NODE, "--max-old-space-size=1300", JS] + batch, capture_output=True, text=True,
                           env=dict(os.environ, OMP_NUM_THREADS="2"))
        log.write(p.stdout)
        if p.returncode:
            bad += 1
            log.write('{"批": %d, "退出码": %d, "stderr": %s}\n' % (i // 30, p.returncode, repr(p.stderr[-300:]).replace('"', "'").join('""')))
print("读了", len(files), "个，出错的批", bad)
sys.exit(1 if bad else 0)

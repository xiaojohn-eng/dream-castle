# -*- coding: utf-8 -*-
"""合装：某几块交了新版，就重导这几块（到一块重导一块）。
用法：nice -n 10 python3 重导.py <块>...      写 changed 就自动挑现盘 sha 和 合装/检查/输入版本.json 对不上的块
步骤：
 1. 这几块旧的块件挪进 合装/分区/旧块件/<时刻>/（留底，不删），再用 分区.mjs 重切桌面、手机两档；
 2. 受影响的包 = 这几块新旧清单里出现过的包，逐包用 合包.mjs 重合（一包一个进程，同时 2 个，每个 ≤1.3 GB）；
 3. 读回.mjs 读这些包；外立面或室外包变了就重出首屏；重算碰撞版；
 4. 更新 输入版本.json 里这几块的 sha，重写 scene.json 和分区表。
日志写 合装/导出/重导-<时刻>.log。"""
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys

R = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))) + "/"
T = R + "合装/工具/"
P = R + "合装/分区/"
E = R + "合装/导出/"
NODE = os.environ.get("NODE", "node")
ENV = dict(os.environ, OMP_NUM_THREADS="2")
ALL = "SHELL_A SHELL_B SITE_A SITE_B SITE_C ZOO ROOF RAIN F2L F2RA F2RB ATR F1A F1B F1C FTN KID PLAY".split()
stamp = datetime.datetime.now().strftime("%H%M%S")
LOG = open(E + "重导-%s.log" % stamp, "a", encoding="utf-8")


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n")
    LOG.flush()


def sha8(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 22), b""):
            h.update(ch)
    return h.hexdigest()[:8]


VF = R + "合装/检查/输入版本.json"
V = json.load(open(VF, encoding="utf-8"))
blocks = sys.argv[1:]
if blocks == ["changed"]:
    blocks = []
    for b in ALL:
        for suf, k in ((".glb", "d"), ("-手机.glb", "m")):
            if sha8(R + "blender/out/" + b + suf) != V[b][k]:
                blocks.append(b)
                break
say("重导的块", blocks)
if not blocks:
    sys.exit(0)

# 1. 旧块件留底、重切
old_pk = set()
bak = P + "旧块件/%s/" % stamp
for b in blocks:
    for t in ("d", "m"):
        mf = P + "清单/%s.%s.json" % (b, t)
        if os.path.exists(mf):
            old_pk |= set(json.load(open(mf, encoding="utf-8"))["包"])
    for pk in os.listdir(P + "块件"):
        for t in ("d", "m"):
            f = P + "块件/%s/%s.%s.glb" % (pk, b, t)
            if os.path.exists(f):
                os.makedirs(bak + pk, exist_ok=True)
                shutil.move(f, bak + pk + "/%s.%s.glb" % (b, t))
bad = 0
new_pk = set()
for b in blocks:
    for t in ("d", "m"):
        p = subprocess.run(["nice", "-n", "10", NODE, "--max-old-space-size=1300", T + "分区.mjs", b, t], capture_output=True, text=True, env=ENV)
        LOG.write(p.stdout[-2000:] + p.stderr[-2000:])
        say("切", b, t, "退出码", p.returncode)
        bad += p.returncode != 0
        mf = P + "清单/%s.%s.json" % (b, t)
        new_pk |= set(json.load(open(mf, encoding="utf-8"))["包"])
    V[b] = dict(V.get(b, {}))
    for suf, k in ((".glb", "d"), ("-手机.glb", "m"), (".blend", "blend")):
        f = R + "blender/out/" + b + suf
        V[b][k] = sha8(f)
        V[b][k + "_mtime"] = int(os.path.getmtime(f))
pk = sorted(old_pk | new_pk)
say("受影响的包", len(pk))

# 2. 合包：同时 2 个进程
jobs = [(id_, t) for id_ in pk for t in ("d", "m")]
run = []
while jobs or run:
    while jobs and len(run) < 2:
        id_, t = jobs.pop(0)
        if not os.path.isdir(P + "块件/" + id_) or not any(f.endswith(".%s.glb" % t) for f in os.listdir(P + "块件/" + id_)):
            for f in (E + "%s.%s.glb" % (id_, t), E + "统计/%s.%s.json" % (id_, t), E + "动画/%s.%s.json" % (id_, t)):
                if os.path.exists(f):
                    os.makedirs(E + "旧/%s/" % stamp, exist_ok=True)
                    shutil.move(f, E + "旧/%s/" % stamp + os.path.basename(f))
            say("包已空，挪走", id_, t)
            continue
        run.append((id_, t, subprocess.Popen(["nice", "-n", "10", NODE, "--expose-gc", "--max-old-space-size=1300", T + "合包.mjs", t, id_],
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=ENV)))
    id_, t, p = run.pop(0)
    out = p.communicate()[0]
    LOG.write(out[-1500:])
    if p.returncode:
        bad += 1
        say("合包出错", id_, t, p.returncode)

# 3. 读回、首屏、碰撞
files = [E + "%s.%s.glb" % (i, t) for i in pk for t in ("d", "m") if os.path.exists(E + "%s.%s.glb" % (i, t))]
p = subprocess.run(["nice", "-n", "10", sys.executable, T + "读回全部.py"] + [os.path.basename(f) for f in files], capture_output=True, text=True, env=ENV)
say("读回", p.stdout.strip(), "退出码", p.returncode)
bad += p.returncode != 0
if any(i == "facade" or i.startswith("out_") for i in pk):
    p = subprocess.run(["nice", "-n", "10", NODE, "--max-old-space-size=1300", T + "首屏.mjs"], capture_output=True, text=True, env=ENV)
    LOG.write(p.stdout[-1500:])
    say("首屏 退出码", p.returncode)
    bad += p.returncode != 0
    p = subprocess.run(["nice", "-n", "10", sys.executable, T + "读回全部.py", "first."], capture_output=True, text=True, env=ENV)
    say("首屏读回", p.stdout.strip())

# 4. 版本、碰撞、scene、分区表
json.dump(V, open(VF + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
os.replace(VF + ".tmp", VF)
p = subprocess.run(["nice", "-n", "10", NODE, "--max-old-space-size=1000", T + "盒子.mjs"], capture_output=True, text=True, env=ENV)
say("刷新件包围盒 退出码", p.returncode, p.stdout.strip()[-200:])
p = subprocess.run(["nice", "-n", "10", NODE, "--max-old-space-size=1000", T + "碰撞.mjs"], capture_output=True, text=True, env=ENV)
say("碰撞 退出码", p.returncode)
bad += p.returncode != 0
for s in ("写场景.py", "分区表.py"):
    p = subprocess.run(["nice", "-n", "10", sys.executable, T + s], capture_output=True, text=True, env=ENV)
    say(s, p.stdout.strip(), "退出码", p.returncode)
    bad += p.returncode != 0
say("重导完", blocks, "出错", bad)
sys.exit(1 if bad else 0)

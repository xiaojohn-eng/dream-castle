# -*- coding: utf-8 -*-
"""配压.py —— 给烘好的几间配光、压图；存的名字和旁记跟 重烘.py 的 press 一样，收图时对得上就直接用，不再压。
用法（在项目根下）：python3 烘焙/脚本/配压.py <烘的夹，如 烘焙/out/r5> <间,间,…>
中庭三间（一楼大厅、二楼回廊、玻璃亭）要给全，它们用同一个曝光。"""
import hashlib, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
P = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
os.chdir(P)
sys.path.insert(0, os.path.join(P, "烘焙/脚本"))
from 光影尺寸 import CAND, LEAD, limits, same_arg
B, rooms = sys.argv[1], sys.argv[2].split(",")
淡 = json.load(open("烘焙/全屋/淡.json", encoding="utf-8")) if os.path.exists("烘焙/全屋/淡.json") else {}      # 新旧相接的敞口，新的一边往旧的过渡
LIMS = json.load(open(os.path.join(P, "烘焙/in/_间面积.json"), encoding="utf-8"))
ENV = dict(os.environ, OMP_NUM_THREADS="2")
sha8 = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:8]
D = lambda r, t: "%s/%s_%s/出" % (B, r, t)
t0 = time.time()
bad = []


def light(r):
    lead = same_arg(B, r)
    for t in "dm":                                          # 整块没烘上的面先从旁边补（大门拱石）
        q, 号 = D(r, t) + "/补黑.号", sha8("烘焙/脚本/补黑.py") + sha8(D(r, t) + "/记录.json")
        if not (os.path.exists(q) and open(q).read() == 号):
            x = subprocess.run([sys.executable, "-W", "ignore", "烘焙/脚本/补黑.py", D(r, t)], capture_output=True, text=True, env=ENV)
            print(x.stdout.strip(), x.stderr[-400:], flush=True)
            if x.returncode:
                bad.append("补黑 " + r); return
            open(q, "w").write(号)
    补 = "".join(sha8(D(r, t) + "/补黑.json") for t in "dm" if len(json.load(open(D(r, t) + "/补黑.json", encoding="utf-8"))))      # 没补过的间，号不变，不重配
    ds = [D(r, "d"), D(r, "m")] + (lead[0][3:].split(",") if lead else [])
    sig, note = sha8("烘焙/脚本/配光.py") + "".join(sha8(d + "/记录.json") for d in ds) + (json.dumps(淡[r], sort_keys=True) if 淡.get(r) else "") + 补, D(r, "m") + "/配光.号"
    if os.path.exists(note) and open(note).read() == sig and all(os.path.exists(D(r, k) + "/配光.json") for k in "dm"):
        return                                              # 烘的和配法都没变，不重配
    x = subprocess.run([sys.executable, "烘焙/脚本/配光.py", D(r, "d"), D(r, "m")] + lead, capture_output=True, text=True, env=ENV)
    print(x.stdout.strip(), x.stderr[-400:], flush=True)
    if not x.returncode and 淡.get(r):
        x = subprocess.run([sys.executable, "烘焙/脚本/淡边.py", D(r, "d"), D(r, "m")], capture_output=True, text=True, env=ENV)
        print(x.stdout.strip(), x.stderr[-400:], flush=True)
    if x.returncode:
        bad.append("配光 " + r)
    else:
        open(note, "w").write(sig)


def press(j):
    r, t, k, l = j
    lim, png, h = limits(r, LIMS[r])[t][k], l["png"], sha8(l["png"])
    cand = CAND[t]
    for n, (kind, q) in enumerate(cand):
        tail = [kind, str(q), "nomip"] + ([str(lim)] if n == len(cand) - 1 else [])
        out = png[:-4] + ".%s%d.ktx2" % (kind, q)
        note, sig = out + ".记.json", [h, tail]
        old = json.load(open(note, encoding="utf-8")) if os.path.exists(note) and os.path.exists(out) else {}
        if old.get("sig") == sig and old.get("sha") == sha8(out):
            g = old["k"]
        else:
            x = subprocess.run(["nice", "-n", "10", "node", "烘焙/脚本/压图.mjs", png, out] + tail, capture_output=True, text=True, env=ENV)
            if x.returncode:
                bad.append("压图 %s %s" % (png, x.stderr[-300:]))
                return
            g = json.loads(x.stdout.strip().split("\n")[-1])
            json.dump({"sig": sig, "sha": sha8(out), "k": g}, open(note, "w", encoding="utf-8"), ensure_ascii=False)
        if g["gz_bytes"] <= lim:
            return


for r_ in rooms:                                            # 一间一间来：两间一起配，加上压图，超过 8G 被系统停过（11:40）
    light(r_)
if not bad:
    jobs = [(r, t, k, l) for r in rooms for t in "dm" for p in json.load(open(D(r, t) + "/配光.json", encoding="utf-8"))["parts"] for k, l in p["layers"].items()]
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(press, jobs))
print("配压好 %d 间，坏 %d，%.0f 秒" % (len(rooms), len(bad), time.time() - t0), *bad[:4], sep="\n")
sys.exit(1 if bad else 0)

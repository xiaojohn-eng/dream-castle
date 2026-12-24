# -*- coding: utf-8 -*-
"""重烘.py —— 点名重烘光影图（起用这一条）。

  python3 重烘.py F1_LIVING F1_WC1 ground        烘这几间和室外地面：拷新包 → 烘 → 配光 → 压图 → 发到网页目录 → 改光照图表
  python3 重烘.py --块 F1C                        这一块名下的房间全烘
  python3 重烘.py --全部                          总图里有包的房间按先后全烘，再烘 ground
  加 --试 <目录>     只写这个目录，不碰线上在用的图和表
  加 --只收          不重烘，只把已经烘好的收进来（断了接着跑也用它）

尺寸、采样、每张多大在 光影尺寸.py，一处改全场用。每间两层：日光层、灯光层（灯光层小一半）。
要 Blender（环境变量 BLENDER 指到它，没设就找 PATH 里的 blender）、装了 numpy 和 Pillow 的 python3、合装/压缩/工具 里 npm ci 过的库。
有显卡就设 CASTLE_BAKE_DEVICE=OPTIX，没设用 CPU，慢很多。中庭三间点一间就三间一起烘。
"""
import hashlib
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
SP = ROOT
os.chdir(ROOT)
BAKE = shlex.quote(os.environ.get("BLENDER", "blender")) + " -b --factory-startup --python-exit-code 3 -t 4 --python 烘焙/脚本/%s -- "
DEV = os.environ.get("CASTLE_BAKE_DEVICE", "CPU")
HERE = os.path.join(SP, "烘焙/脚本")
IN = os.path.join(SP, "烘焙/in")
OUT = os.path.join(SP, "烘焙/out/r5")
EXP = os.path.join(ROOT, "合装/导出")
PY = sys.executable
BATCH = os.path.join(IN, "_批号.json")
KFILE = os.path.join(ROOT, "烘焙/光影倍数.json")

sys.path.insert(0, HERE)
from 光影尺寸 import ATRIUM, CAND, FIRST, SIZE, limits, same_arg, size_of as _size      # noqa: E402
MIX = {"day": [1.0, 0.3], "dusk": [0.38, 0.46], "night": [0.0, 0.5]}   # 顶层 light_mix，客厅真网页里量着定的（配光.py 已照「室内光.py」配好每间）
GROUND = (3520, 2048, 256, 1200000, 300000)                 # 桌面、手机边长，采样，上限。压图工具一张最多 1258 万点，4096 见方压不了

plan = json.load(open(os.path.join(ROOT, "00-设计/master_plan.json"), encoding="utf-8"))
ROOMS = {r["id"]: r for r in plan["rooms"]}


def size_of(room):
    return _size(room, ROOMS[room]["area_m2"])


def sha8(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:8]


def opt(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def shells(level):
    return [r for r in ROOMS if ROOMS[r]["level"] == level and os.path.exists("%s/shell_%s.m.glb" % (EXP, r))]


def occluders(room):
    """挡光的：同层邻间外壳、中庭一串（从一楼通到玻璃顶）、外立面。少了后两样，太阳会从中庭顶上漏进朝北的客厅。"""
    rs = [r for r in dict.fromkeys(shells(ROOMS[room]["level"]) + ["F1_HALL", "F2_GALLERY", "RF_PAVILION"]) if r != room]
    near = ["furn_" + r for r in ATRIUM if r != room] if room in ATRIUM else []      # 中庭上下三层：柱子、楼梯、玻璃顶的骨架互相挡光，灯互相照
    return ["shell_" + r for r in rs] + ["facade"] + near


def bake_cmd(room, tier):
    s = size_of(room)
    big, small = (s[0], s[1]) if tier == "d" else (s[2], s[3])
    names = occluders(room)
    occ = ",".join("烘焙/in/%s.m.glb" % f for f in names if not f.startswith("furn_"))
    near = ",".join("烘焙/in/%s.m.glb" % f for f in names if f.startswith("furn_"))
    return (BAKE % "bake_fine.py" +
            "--room %s --tier %s --shell 烘焙/in/shell_%s.%s.glb --furn 烘焙/in/furn_%s.%s.glb "
            "--hdri 烘焙/in/qwantani_mid_morning_puresky_2k.hdr --hdri-rot 9 --device %s --plans 出:%d:%d:%d --occ %s %s"
            "--out 烘焙/out/r5/%s_%s" % (room, tier, room, tier, room, tier, DEV, big, small, s[4], occ, "--near %s " % near if near else "", room, tier))


def ground_cmd():
    return (BAKE % "bake_ground.py" +
            "--pkgs 烘焙/in/first.d.glb --step 1 --res %d --samples %d --hdri 烘焙/in/qwantani_mid_morning_puresky_2k.hdr "
            "--hdri-rot 9 --device %s --out 烘焙/out/r5/ground" % (GROUND[0], GROUND[2], DEV))


def copy_in(rooms, ground):
    want = ["%s_%s.%s.glb" % (k, r, t) for r in rooms for k in ("shell", "furn") for t in "dm"]
    want += ["%s.m.glb" % f for r in rooms for f in occluders(r)]
    want += ["first.d.glb"] if ground else []
    n, shas = 0, {}
    for f in sorted(set(want)):
        a, b = os.path.join(EXP, f), os.path.join(IN, f)
        shas[f] = sha8(a)
        if not os.path.exists(b) or sha8(b) != shas[f]:
            shutil.copy2(a, b)
            n += 1
    json.dump({r["id"]: r["polygon"] for r in plan["rooms"]}, open(os.path.join(IN, "_多边形.json"), "w"))
    json.dump({r["id"]: r["area_m2"] for r in plan["rooms"]}, open(os.path.join(IN, "_间面积.json"), "w"))
    print("输入包 %d 个，换新 %d 个" % (len(shas), n))
    return shas


def press(layer, tier, lim, etc1s_only=False):
    """从最好的档试起，合格就停；换完编码档还超才降边长。"""
    cand = CAND["m" if etc1s_only else tier]
    png = layer["png"]
    node, mjs = os.environ.get("NODE", "node"), os.path.join(HERE, "压图.mjs")
    for i, (kind, q) in enumerate(cand):
        out = png[:-4] + ".%s%d.ktx2" % (kind, q)
        a = ["nice", "-n", "10", node, mjs, png, out, kind, str(q), "nomip"] + ([str(lim)] if i == len(cand) - 1 else [])
        note, sig = out + ".记.json", [sha8(png), a[7:]]            # 图和参数都没变，就用上次压好的
        old = json.load(open(note, encoding="utf-8")) if os.path.exists(note) and os.path.exists(out) else {}
        if old.get("sig") == sig and old.get("sha") == sha8(out):
            k = old["k"]
        else:
            r = subprocess.run(a, capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(r.stderr[-600:])
            k = json.loads(r.stdout.strip().split("\n")[-1])
            json.dump({"sig": sig, "sha": sha8(out), "k": k}, open(note, "w", encoding="utf-8"), ensure_ascii=False)
        if k["gz_bytes"] <= lim:
            break
    return dict(ktx2=out, px=k["px"], gz=k["gz_bytes"], bytes=k["bytes"], codec=("UASTC RDO %d" if kind == "d" else "ETC1S %d") % q,
                over=k["gz_bytes"] > lim)


def fix_of(room):
    """手调：光影倍数.json 里 {"F1_LIVING": {"灯光": 1.1, "日光": 0.9}}，没写就是 1。平时不用写，亮度和颜色由 配光.py 照「室内光.py」自动配。"""
    d = json.load(open(KFILE, encoding="utf-8")) if os.path.exists(KFILE) else {}
    x = dict({"日光": 1.0, "灯光": 1.0}, **d.get(room, {}))
    return [str(x["灯光"]), str(x["日光"])]


def fresh(room, t):
    """这一批的结果到了没有：有记录，而且号对得上。"""
    f = "%s/%s_%s/出/记录.json" % (OUT, room, t)
    if not os.path.exists(f):
        return False
    want = json.load(open(BATCH, encoding="utf-8")).get(room) if os.path.exists(BATCH) else None
    return not want or json.load(open(f, encoding="utf-8")).get("batch") == want


def collect(room, base):
    """收一间：压图、改名、发布，返回光照图表的条目。"""
    dst, pub = os.path.join(base["bake"], room), base["pub"]
    os.makedirs(dst, exist_ok=True)
    os.makedirs(pub, exist_ok=True)
    ds = ["%s/%s_%s/出" % (OUT, room, t) for t in "dm"]
    done = all(os.path.exists(d + "/配光.json") and os.path.getmtime(d + "/配光.json") >= os.path.getmtime(d + "/记录.json") for d in ds)
    if not done or fix_of(room) != ["1.0", "1.0"]:                # 配压过的直接用；手调过倍数的在这里重配
        r = subprocess.run(["nice", "-n", "10", PY, os.path.join(HERE, "配光.py")] + ds + fix_of(room) + same_arg(OUT, room), capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS="2"))
        if r.returncode:
            raise RuntimeError(r.stderr[-600:])
        print(r.stdout.strip(), flush=True)
    lim = limits(room, ROOMS[room]["area_m2"])
    recs = {t: json.load(open(d + "/配光.json", encoding="utf-8")) for t, d in zip("dm", ds)}
    jobs = [(t, i, k, l) for t in "dm" for i, p in enumerate(recs[t]["parts"]) for k, l in p["layers"].items()]
    with ThreadPoolExecutor(3) as ex:
        done = list(ex.map(lambda j: press(j[3], j[0], lim[j[0]][j[2]]), jobs))
    glbs = {}
    for t in "dm":
        for tag in ("shell", "furn"):
            f = "%s_%s.lm.%s.glb" % (tag, room, t)
            shutil.copyfile("%s/%s_%s/出/%s" % (OUT, room, t, f), os.path.join(dst, f))
            glbs.setdefault(tag, {})[t] = {"file": os.path.relpath(os.path.join(dst, f), ROOT), "sha8": sha8(os.path.join(dst, f)),
                                           "bytes": os.path.getsize(os.path.join(dst, f))}
    f = OUT + "/曝光.json"                                       # 可有可无：每间再乘几倍，想调亮调暗就写在这里，如 {"F1_LIVING": {"day": 1.1, "lamp": 1.0}}
    ev = json.load(open(f, encoding="utf-8")).get(room, {}) if os.path.exists(f) else {}
    es = {}
    for (t, i, k, l), r in zip(jobs, done):
        p = recs[t]["parts"][i]
        e = es.setdefault(i, {"id": "lm_%s_%d" % (room, i), "room": room, "index": i, "part_zh": p["part_zh"], "layers": 2,
                              "area_m2": ROOMS[room]["area_m2"], "files": {}, "px": {}, "gz_bytes": {}, "full": {}, "codec": {},
                              "over_budget": {}, "texel_per_m": {}, "uv_channel": 1, "color_space": "srgb", "flip_y": False,
                              "lights_off": recs["d"]["lights_off"], "mesh_glb": glbs})
        x = e if k == "day" else e.setdefault("lamp", {"files": {}, "px": {}, "gz_bytes": {}, "full": {}, "codec": {}, "over_budget": {}})
        name = "lm_%s_%d.%s.%s.%s.ktx2" % (room, i, k, t, sha8(r["ktx2"]))
        shutil.copyfile(r["ktx2"], os.path.join(pub, name))
        os.chmod(os.path.join(pub, name), 0o644)
        x["files"][t], x["px"][t], x["gz_bytes"][t] = "lm/" + name, r["px"], r["gz"]
        x["full"][t], x["codec"][t], x["over_budget"][t] = l["full"], r["codec"], r["over"]
        e["texel_per_m"][t] = p["texel_per_m"]
    for e in es.values():
        for x, layer in ((e, "day"), (e.get("lamp") or {}, "lamp")):
            for t, key in (("d", "intensity"), ("m", "intensity_m")):
                if t in x.get("full", {}):
                    x[key] = round(math.pi * x["full"][t] * ev.get(layer, 1.0), 5)
    return [es[i] for i in sorted(es)]


def collect_ground(base):
    rec = json.load(open(OUT + "/ground/记录.json", encoding="utf-8"))
    png = rec["png"]
    nm = os.path.join(ROOT, "合装/压缩/工具/node_modules/x.js")
    js = ("const {createRequire}=await import('node:module');const s=createRequire(process.argv[1])('sharp');const n=+process.argv[4];"
          "await s(process.argv[2]).resize(n,n,{kernel:'cubic'}).png().toFile(process.argv[3]);")

    def shrink(tag, n):
        out = os.path.join(os.path.dirname(png), "ground.%s.%d.png" % (tag, n))
        subprocess.run([os.environ.get("NODE", "node"), "--input-type=module", "-e", js, nm, png, out, str(n)], check=True)
        return out
    small = shrink("m", GROUND[1])
    if rec["res"] > GROUND[0]:
        png_d = shrink("d", GROUND[0])
    else:
        png_d = png
    g = {"files": {}, "px": {}, "gz_bytes": {}, "over_budget": {}, "bounds": rec["bounds"], "uv_channel": 1, "color_space": "srgb",
         "flip_y": False, "intensity": 12.566,
         "uv_zh": "只贴给地面网格（extras x_ground: true）；TEXCOORD_1 = ((x−xmin)/(xmax−xmin), (y−ymin)/(ymax−ymin))，项目坐标"}
    for t, p, lim in (("d", png_d, GROUND[3]), ("m", small, GROUND[4])):
        r = press({"png": p}, t, lim, etc1s_only=True)
        name = "ground.%s.%s.ktx2" % (t, sha8(r["ktx2"]))
        os.makedirs(base["pub"], exist_ok=True)
        shutil.copyfile(r["ktx2"], os.path.join(base["pub"], name))
        os.chmod(os.path.join(base["pub"], name), 0o644)
        g["files"][t], g["px"][t], g["gz_bytes"][t], g["over_budget"][t] = "lm/" + name, r["px"], r["gz"], r["over"]
    return g


def save_table(path, change):
    t = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {"contract": "数据约定-v2", "lightmaps": []}
    change(t)
    t["light_mix"] = MIX
    t["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False, indent=1)
    os.replace(path + ".new", path)


def main():
    trial = opt("--试")
    base = {"bake": os.path.join(ROOT, "烘焙"), "pub": os.path.join(ROOT, "web/public/data/lm")}
    if trial:
        base = {"bake": os.path.abspath(trial), "pub": os.path.join(os.path.abspath(trial), "lm")}
        os.makedirs(base["bake"], exist_ok=True)
    table = os.path.join(base["bake"], "光照图表.json")
    names = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] not in ("--试", "--块")]
    if "--全部" in sys.argv:
        names = [r for r in ROOMS if os.path.exists("%s/shell_%s.d.glb" % (EXP, r)) and os.path.exists("%s/furn_%s.d.glb" % (EXP, r))] + ["ground"]
    if opt("--块"):
        names += [r["id"] for r in plan["rooms"] if opt("--块") in str(r["module"])]
    bad = [n for n in names if n != "ground" and n not in ROOMS]
    if bad or not names:
        sys.exit("没有这间：%s\n%s" % (bad, __doc__))
    if set(names) & set(ATRIUM):
        names += ATRIUM
    ground = "ground" in names
    rooms = sorted(set(n for n in names if n != "ground"), key=lambda r: (FIRST.index(r) if r in FIRST else 99, r))
    if "--只收" not in sys.argv:
        os.makedirs(IN, exist_ok=True)
        copy_in(rooms, ground)
        bid = time.strftime("%m%d%H%M%S")            # 这批的号写进每间的记录；收的时候对号，免得把上一次的当成这次的
        ids = json.load(open(BATCH, encoding="utf-8")) if os.path.exists(BATCH) else {}
        ids.update({r: bid for r in rooms})
        json.dump(ids, open(BATCH, "w", encoding="utf-8"))
        cmds = [bake_cmd(r, t) + " --batch " + bid for r in rooms for t in "dm"] + ([ground_cmd()] if ground else [])
        if rooms:
            cmds.append(shlex.quote(PY) + " 烘焙/脚本/配压.py 烘焙/out/r5 " + ",".join(rooms))
        nm = "_这批_%d.sh" % time.time()
        sh = os.path.join(IN, nm)
        with open(sh, "w", encoding="utf-8") as f:
            f.write("BAD=0\n" + "".join("%s || BAD=1\n" % c for c in cmds) + "exit $BAD\n")
        print("开烘：%d 间%s。断了就加 --只收 接着来" % (len(rooms), "和室外地面" if ground else ""), flush=True)
        subprocess.run(["bash", sh], cwd=ROOT)
    ok = []
    for r in rooms:
        if not all(fresh(r, t) for t in "dm"):
            print("%s 没出，往上翻看 Blender 报了什么" % r)
            continue
        es = collect(r, base)
        save_table(table, lambda t: t.update(lightmaps=[e for e in t["lightmaps"] if e["room"] != r] + es))
        ok.append(r)
        print(r, " ".join("%s:%s/%s 边 %d+%d KB" % (e["part_zh"][:2], e["px"]["d"], e["px"]["m"], e["gz_bytes"]["d"] // 1000,
                                                    e.get("lamp", {}).get("gz_bytes", {}).get("d", 0) // 1000) for e in es), flush=True)
    if ground:
        if os.path.exists(OUT + "/ground/记录.json"):
            g = collect_ground(base)
            save_table(table, lambda t: t.update(ground=g))
            print("ground", g["px"], g["gz_bytes"])
        else:
            print("ground 没出")
    print("收好 %d / %d 间" % (len(ok), len(rooms)))
    sys.exit(0 if len(ok) == len(rooms) else 1)


main()

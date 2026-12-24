# -*- coding: utf-8 -*-
"""合装：写 合装/scene.json（数据约定 v2 第五节）。
读：合装/导出/统计/*.json（各包大小、三角）、合装/导出/动画/*.d.json（各包会动的节点，extras 已按 v2 统一）、
    合装/检查/输入版本.json（各块 sha）、渲染/块版本.json（检查过没有）、
    blender/out/FTN.anim.json、SITE_C.anim.json、PLAY-coaster.json、00-设计/master_plan.json。
写：合装/scene.json；过山车数据原样拷成 合装/导出/anim/coaster.<hash8>.json。
光照图（lightmaps）、地面阴影图（ground.files）、共用贴图（textures_shared、uses_tex）先空着：后一步填。
packages[].files 先写合装/导出里的未压缩文件名；gz_bytes 先空，压完写进去并改成带 hash 的文件名。
用法：nice -n 10 python3 写场景.py"""
import datetime
import glob
import hashlib
import json
import os
import re
import shutil

R = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))) + "/"
E = R + "合装/导出/"
plan = json.load(open(R + "00-设计/master_plan.json", encoding="utf-8"))
rooms = {r["id"]: r for r in plan["rooms"]}
ver = json.load(open(R + "合装/检查/输入版本.json", encoding="utf-8"))
try:
    bv = json.load(open(R + "渲染/块版本.json", encoding="utf-8"))
except Exception:
    bv = {}

BLOCKS = "SHELL_A SHELL_B SITE_A SITE_B SITE_C ZOO ROOF RAIN F2L F2RA F2RB ATR F1A F1B F1C FTN KID PLAY".split()


def latest_page(b):
    best, rank = "v1", 1
    for f in glob.glob(R + "blender/out/%s-说明*.md" % b):
        m = re.search(r"-说明-(v(\d+)|h29)\.md$", f)
        if not m:
            continue
        if m.group(2) and int(m.group(2)) > rank:
            best, rank = "v" + m.group(2), int(m.group(2))
        elif m.group(1) == "h29" and rank < 2:
            best = "h29"
    return best


def reviewed(b):
    v = bv.get(b) if isinstance(bv, dict) else None
    if isinstance(v, dict):
        return v.get("reviewed", v.get("检查过"))
    if isinstance(bv, dict) and isinstance(bv.get("blocks"), dict):
        v = bv["blocks"].get(b, {})
        return v.get("reviewed", v.get("检查过"))
    return None


blocks = [{"code": b, "version_zh": latest_page(b), "blend_sha8": ver[b]["blend"],
           "glb_sha8": {"d": ver[b]["d"], "m": ver[b]["m"]}, "reviewed": reviewed(b)} for b in BLOCKS]

# ---------- 包 ----------
BUD = {"first": (3.0, 2.0), "facade": (2.5, 1.0), "out_s": (4.0, 1.6), "out_w": (1.5, 0.7), "out_n": (2.5, 1.0), "out_nw": (1.8, 0.9)}
# 第 5 版按包上限（桌面 / 手机 MB，计划 2.7）。压缩包清单里写的上限也让位给它，见下面填 files 那段之后
BUD5 = {"out_nw": (3.2, 1.1), "out_w": (3.0, 1.0), "out_n": (3.5, 1.2), "out_s": (2.1, 0.7),
        "furn_F2_RAIN": (3.8, 1.3), "furn_F1_HALL": (1.9, 0.65), "furn_F2_GALLERY": (0.6, 0.27),
        "furn_RF_PAVILION": (0.7, 0.28), "furn_F1_PLAY": (1.0, 0.35), "furn_F1_PETS": (1.6, 0.45)}


def furn_budget(a):
    return (0.3, 0.15) if a <= 15 else (0.8, 0.35) if a <= 60 else (1.6, 0.7)


st = {}
for f in glob.glob(E + "统计/*.json"):
    j = json.load(open(f, encoding="utf-8"))
    st.setdefault(j["包"], {})[j.get("档", "one")] = j
NEAR = json.load(open(R + "合装/粗件/粗件.json", encoding="utf-8"))["包"] if os.path.exists(R + "合装/粗件/粗件.json") else []
packages = []
for pid in sorted(st):
    s = st[pid]
    one = s.get("d") or s.get("m") or s.get("one")
    p = {"id": pid}
    if pid == "first":
        p.update(kind="first", load="first")
    elif pid == "facade":
        p.update(kind="facade", load="idle")
    elif pid.startswith("out_"):
        p.update(kind="out", load="idle")
    elif pid.startswith("col_"):
        p.update(kind="col", load="walk", level=None if pid == "col_out" else pid[4:])
    elif pid.startswith("shell_") or pid.startswith("furn_"):
        rid = pid.split("_", 1)[1]
        r = rooms.get(rid, {})
        p.update(kind=pid.split("_")[0], level=r.get("level"), room=rid, area_m2=r.get("area_m2"),
                 load="level" if pid.startswith("shell_") else "room")
    p["blocks"] = one.get("块", []) if isinstance(one.get("块"), list) else []
    if pid.startswith("col_"):
        p["files"] = {"one": "合装/导出/%s.glb" % pid}
        p["bytes"] = {"one": one["字节"]}
        p["gz_bytes_raw"] = {"one": one["gzip9字节"]}
        p["sha8"] = {"one": one["sha8"]}
        p["budget_mb"] = {"d": 0.3, "m": 0.3}
    else:
        p["files"] = {t: "合装/导出/%s.%s.glb" % (pid, t) for t in ("d", "m") if t in s}
        p["bytes"] = {t: s[t]["字节"] for t in ("d", "m") if t in s}
        p["gz_bytes_raw"] = {t: s[t]["gzip9字节"] for t in ("d", "m") if t in s}
        p["sha8"] = {t: s[t]["sha8"] for t in ("d", "m") if t in s}
        p["tris"] = {t: s[t].get("三角") for t in ("d", "m") if t in s}
        if pid == "out_far":
            p["budget_note_zh"] = "外围地面：≤2,000 三角、1 套贴图；照 渲染/外围地面.blend，离庄园边界 150 m 切边，网页靠雾盖住边"
            p["fog_edge_m"] = 150
        if pid in BUD:
            p["budget_mb"] = {"d": BUD[pid][0], "m": BUD[pid][1]}
        elif p.get("kind") == "furn":
            b = furn_budget(p.get("area_m2") or 0)
            p["budget_mb"] = {"d": b[0], "m": b[1]}
        elif p.get("kind") == "shell":
            p["budget_mb_note_zh"] = "房壳间片按层合计算：F1、F2 各 2.5 / 1.0，屋顶层 1.2 / 0.5"
    for x in NEAR:                                               # 手机远粗近细：细包走近才下
        if pid in (x["细"], x["粗"]):
            p["only"] = "m"
        if pid == x["细"]:
            p.update(load="near", near={"far": x["粗"], "r": x["米"], "box": x["盒"]})
    p["gz_bytes"] = None
    p["lightmaps"] = []
    p["uses_tex"] = []
    packages.append(p)

# ---------- 动画 ----------
A = []
for f in sorted(glob.glob(E + "动画/*.d.json")):
    A += json.load(open(f, encoding="utf-8"))
by = lambda k: [a for a in A if a.get("anim") == k]
# 钟摆锤的原点在自己正中，照它转看不出在摆。吊点是摆杆的上端，摆杆跟着一起摆（ROOF.py 第 4 版）
for a in A:
    if a["node"] == "ROOF_钟摆锤" and "x_pivot" not in a:
        a["x_pivot"], a["x_with"] = [0, -0.05, 12.22], ["ROOF_钟摆杆"]
# 这 4 扇门建模时原点在门板正中，照它转就成了旋转门。合页边按拉手、门锁的对面定（F2L.py、ROOF.py 第 4 版），都往外开。
# 模型以后自己写了 x_hinge，就用模型的
HINGE_FIX = {"F2L_隔间门_0": ([-10.4, 15.975], 90), "F2L_隔间门_1": ([-10.4, 16.975], 90),
             "ROOF_淋浴玻璃门_0": ([11.94, 7.4], -90), "ROOF_淋浴玻璃门_1": ([13.84, 7.4], -90)}
for a in A:
    if a["node"] in HINGE_FIX and "x_hinge" not in a:
        a["x_hinge"], a["x_open_deg"] = HINGE_FIX[a["node"]]
        a["x_hinge_note_zh"] = "合装补的合页点，原模型原点在门板正中"
strip = lambda a: {k: v for k, v in a.items() if k not in ("anim",)}
anim = {"doors": [strip(a) for a in by("door")], "elevator": {}, "coaster": {}, "fountains": [], "waters": [], "fish": [],
        "animals": [strip(a) for a in by("animal")], "birds": [strip(a) for a in by("bird")],
        "butterflies": [strip(a) for a in by("butterfly")], "fireflies": {},
        "clock_hands": [strip(a) for a in by("clock_hand")], "pendulums": [strip(a) for a in by("pendulum")],
        # 约定 v3：会转的设施。pos 是合包时（压缩前）的节点原点，座舱的吊轴点认它
        "spins": [strip(a) for a in by("spin")],
        # 会动的件压缩前的原点（项目坐标，米）。压缩会把节点原点挪走，网页照这张表放回去再动
        "origins": {a["node"]: a["pos"] for a in A if a.get("pos") and a.get("anim") != "spin"}}
cab = by("elevator_cab")
anim["elevator"] = {"cab": strip(cab[0]) if cab else None, "doors": [strip(a) for a in by("elevator_door")],
                    "note_zh": "开轿厢门时，x_level 同一层的层门（x_landing_door=true）一起滑开"}
ftn = json.load(open(R + "blender/out/FTN.anim.json", encoding="utf-8"))
anim["fountains"] = ftn.get("fountains", [])
anim["waters"] = ftn.get("waters", []) + [strip(a) for a in by("water") + by("fountain_water") if not a["node"].startswith("FTN_")]
anim["fish"] = ftn.get("fish", []) + [strip(a) for a in by("fish") if not a["node"].startswith("FTN_")]
sc = json.load(open(R + "blender/out/SITE_C.anim.json", encoding="utf-8"))
anim["butterflies"] = sc.get("butterflies", []) + anim["butterflies"]
anim["birds"] = sc.get("birds", []) + anim["birds"]
anim["fireflies"] = sc.get("fireflies", {})
cz = open(R + "blender/out/PLAY-coaster.json", "rb").read()
h8 = hashlib.sha256(cz).hexdigest()[:8]
os.makedirs(E + "anim", exist_ok=True)
shutil.copyfile(R + "blender/out/PLAY-coaster.json", E + "anim/coaster.%s.json" % h8)
os.chmod(E + "anim/coaster.%s.json" % h8, 0o644)
anim["coaster"] = {"file": "data/anim/coaster.%s.json" % h8, "cars": [a["node"] for a in by("coaster_car")]}

# ---------- 光照图：烘焙的人交 烘焙/光照图表.json 后照它填（由合装合进 scene.json） ----------
LM = R + "烘焙/光照图表.json"
lightmaps, ground_files, lm_note = [], {}, "烘焙/光照图表.json 还没交，lightmaps 先空着"
ground_extra = {}
light_mix = None


def lm_path(v):
    # 光照图照约定 v2 第六节放 web/public/data/lm/，表里还写 lightmaps/ 的改成 lm/（烘焙的人在挪）
    return "lm/" + v[len("lightmaps/"):] if isinstance(v, str) and v.startswith("lightmaps/") else v


if os.path.exists(LM):
    raw = json.load(open(LM, encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("lightmaps", [])
    light_mix = raw.get("light_mix") if isinstance(raw, dict) else None       # 两层光影图三个钟点的配比，照抄
    need = ("id", "room", "index", "files")
    for it in items:
        if not all(k in it for k in need):
            continue
        it = dict(it)
        if isinstance(it.get("files"), dict):
            it["files"] = {k: lm_path(v) for k, v in it["files"].items()}
        it.setdefault("uv_channel", 1); it.setdefault("color_space", "srgb"); it.setdefault("flip_y", False); it.setdefault("intensity", 12.566)
        lightmaps.append(it)
    if isinstance(raw, dict) and isinstance(raw.get("ground"), dict):
        ground_files = {k: lm_path(v) for k, v in raw["ground"].get("files", {}).items()}
        # 收尾：表里 ground 除烘焙过程（bake）外的键都抄过来（bytes、gz_bytes、budget_mb、uv_zh 等），files 照上面改好的
        ground_extra = {k: v for k, v in raw["ground"].items() if k not in ("files", "bake")}
    lm_note = "照 烘焙/光照图表.json（sha %s）填了 %d 张" % (hashlib.sha256(open(LM, "rb").read()).hexdigest()[:8], len(lightmaps))
    byroom, meshes = {}, {}
    for it in lightmaps:
        byroom.setdefault(it["room"], []).append(it["id"])
        if isinstance(it.get("mesh_glb"), dict):
            meshes[it["room"]] = it["mesh_glb"]
    for p in packages:
        rm = "facade" if p.get("kind") == "facade" else p.get("room")      # 外墙没有间名；外门朝屋里那面单有一张图（r9 起）
        if p.get("kind") in ("shell", "furn", "facade") and rm in byroom:
            p["lightmaps"] = byroom[rm]
            mg = meshes.get(rm, {}).get(p["kind"])
            if isinstance(mg, dict) and mg:
                # 光照图只对得上烘焙的人展过第二套 UV、拆过实例的那份网格，包的文件改指它（原件留在 files_unbaked）
                p["files_unbaked"] = p.get("files")
                p["files"] = mg
                p["files_note_zh"] = "照 烘焙/光照图表.json 的 mesh_glb，用烘焙后的网格（带 TEXCOORD_1、x_lm）"

# ---------- 压缩版：照 合装/压缩/包清单.json 抄 files、bytes、gz_bytes、sha8、uses_tex（维护单  第 1 条） ----------
# files 相对 web/public/data/（约定 v2 第五节例子 models/…）。未压缩件留在 files_raw、bytes_raw、sha8_raw。
# 碰撞版包清单只有一档 c，照约定 packages[].files 的 d、m 两键写，两档指同一份。
# uses_tex 照约定写成一个列表（两档的贴图 id 合在一起；每张共用贴图本来就只属一档），按档分开的另写 uses_tex_by_tier。
# 挂了光照图的包：网页上那份压缩件里有 x_lm 节点才挂；没有就先摘下，光照图行挪到 lightmaps_pending（网页照 lights_off 关灯会让房间变黑）。
PK = R + "合装/压缩/包清单.json"
PUB = R + "web/public/data/"
pack_note, textures_shared, lightmaps_pending = "合装/压缩/包清单.json 还没交，files 指未压缩件", [], []
KIND_ORDER = {"first": 0, "facade": 1, "out": 2, "shell": 3, "furn": 4, "col": 5}


def kind_of(pid):
    return pid if pid in ("first", "facade") else pid.split("_", 1)[0]


def two(dct):
    if isinstance(dct, dict) and "c" in dct:
        return {"d": dct["c"], "m": dct["c"]}
    return dict(dct or {})


def has_xlm(rel):
    try:
        with open(PUB + rel, "rb") as fh:
            fh.read(12)
            n = int.from_bytes(fh.read(4), "little")
            fh.read(4)
            j = json.loads(fh.read(n))
        return any("x_lm" in (nd.get("extras") or {}) for nd in j.get("nodes", []))
    except OSError:
        return False


LEDGER = R + "合装/scene存底/lm来源.json"   # 包 id → 挂图时的 .lm 压缩件 sha8 和烘焙网格 sha8（各档）
ledger = json.load(open(LEDGER, encoding="utf-8")) if os.path.exists(LEDGER) else {}


def file_sha8(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 22), b""):
            h.update(ch)
    return h.hexdigest()[:8]


def src_sha8(s):
    if isinstance(s, dict):
        if s.get("sha8"):
            return s["sha8"]
        s = s.get("file")
    return file_sha8(R + s) if s and os.path.exists(R + s) else None


def lm_fresh(p, lmc):
    # 09:19 那次：烘焙重烘了主卧手机档（网格换了第二套 UV），压缩乙还没重压，新光照图配旧网格会贴错。
    # 09:37 那次：烘焙把雨林网格原样重存（sha 没变），只看文件时间会误拦。所以先查账：
    #   这个 .lm 压缩件记过账、烘焙网格 sha 也和账上一样 → 对得上；.lm 没换、网格 sha 换了 → 旧，先不挂；
    #   没记过账（或 .lm 换了）→ 按文件时间判：每档 .lm 压缩件要比同档烘焙网格新，新就记账。
    src = (meshes.get("facade" if p.get("kind") == "facade" else p.get("room"), {}) if os.path.exists(LM) else {}).get(p.get("kind"), {})
    cur_lm = two(lmc.get("sha8"))
    cur_mesh = {t: src_sha8(src.get(t)) for t in lmc.get("files", {})}
    e = ledger.get(p["id"])
    if e and e.get("lm") == cur_lm:
        if e.get("mesh") == cur_mesh:
            return True
        p["lm_stale_zh"] = "烘焙网格换了（账上 %s，现在 %s），.lm 压缩件 %s 是按旧网格压的，等压缩乙重压" % (e.get("mesh"), cur_mesh, cur_lm)
        return False
    for t, rel in lmc.get("files", {}).items():
        s = src.get(t)
        s = s.get("file") if isinstance(s, dict) else s
        if s and os.path.exists(R + s) and os.path.getmtime(R + s) > os.path.getmtime(PUB + rel):
            p["lm_stale_zh"] = "%s 档 .lm 压缩件比烘焙网格 %s 旧，等压缩乙重压" % (t, s)
            return False
    ledger[p["id"]] = {"lm": cur_lm, "mesh": cur_mesh}
    return True


if os.path.exists(PK):
    pk = json.load(open(PK, encoding="utf-8"))
    PP = pk.get("packages", {})
    # 先逐包判 .lm 压缩件能不能用，再按整间定：同一间的房壳、家具有一件对不上，整间都先不挂
    # （那次房壳挂了、家具没挂；网页照 lights_off 关灯，没光照图的家具会变暗）
    use_lm, room_bad = {}, {}
    for p in packages:
        if not p.get("lightmaps"):
            continue
        lmc = PP.get(p["id"] + ".lm")
        use_lm[p["id"]] = bool(lmc and all(os.path.exists(PUB + v) for v in lmc.get("files", {}).values())
                               and has_xlm(lmc["files"].get("d", "")) and lm_fresh(p, lmc))
        if not use_lm[p["id"]]:
            room_bad.setdefault(p.get("room"), []).append(p["id"])
    for p in packages:
        if use_lm.get(p["id"]) and p.get("room") in room_bad:
            p["lm_stale_zh"] = "本包对得上，但同一间的 %s 还没对上，整间先不挂" % "、".join(room_bad[p["room"]])
    got, missing = 0, []
    for p in packages:
        c = PP.get(p["id"])
        if not c or not all(os.path.exists(PUB + v) for v in c.get("files", {}).values()):
            missing.append(p["id"])
            continue
        # 有光照图的包：压缩乙另发 <包id>.lm（烘焙展过第二套 UV、拆过实例的那份压的），文件都在、带 x_lm 就改指它；没 .lm 的照常（下面挪 pending）
        lmc = PP.get(p["id"] + ".lm") if p.get("lightmaps") else None
        if lmc and use_lm.get(p["id"]) and not room_bad.get(p.get("room")):
            p["files_unlit"] = two(c["files"])
            p["lm_package"] = p["id"] + ".lm"
            c = lmc
        raw_files = p.pop("files_unbaked", None) or p["files"]
        lm_src = p["files"] if raw_files is not p["files"] else None
        p.pop("files_note_zh", None)
        p["files_raw"], p["bytes_raw"], p["sha8_raw"] = raw_files, p.pop("bytes", None), p.pop("sha8", None)
        p["files"], p["bytes"], p["gz_bytes"], p["sha8"] = two(c["files"]), two(c.get("bytes")), two(c.get("gz_bytes")), two(c.get("sha8"))
        if c.get("gz_with_tex"):
            p["gz_with_tex"] = two(c["gz_with_tex"])
        ut = c.get("uses_tex") or {}
        p["uses_tex"] = sorted({t for v in ut.values() for t in v}) if isinstance(ut, dict) else list(ut)
        if isinstance(ut, dict) and ut:
            p["uses_tex_by_tier"] = ut
        bm = two(c.get("budget_mb"))
        if any(v is not None for v in bm.values()):
            p["budget_mb"] = bm
        p["verdict"] = two(c.get("verdict")) or None
        if p.get("lightmaps") and not has_xlm(p["files"].get("d", "")):
            p["lightmaps_pending"] = p["lightmaps"]
            p["lightmaps"] = []
            if lm_src:
                p["files_lm_src"] = lm_src
            p["lm_note_zh"] = "网页上的压缩件还不是烘焙后的网格（没有 x_lm、TEXCOORD_1），光照图先不挂；压缩乙压好 .lm 包发布后改指它再挂"
        got += 1
    ready = {l for p in packages for l in p.get("lightmaps", [])}
    lightmaps_pending = [l for l in lightmaps if l["id"] not in ready]
    lightmaps = [l for l in lightmaps if l["id"] in ready]
    for tid, t in sorted((pk.get("textures_shared") or {}).items()):
        users = [u for tier in sorted(t.get("packages", {})) for u in t["packages"][tier]]
        first_pkg = min(users, key=lambda u: (KIND_ORDER.get(kind_of(u), 9), users.index(u))) if users else None
        # 照约定只写 id、files、first_package，另加 bytes；谁用它看各包的 uses_tex，不再重复列包
        textures_shared.append({"id": tid, "files": t.get("files", {}), "bytes": t.get("bytes", {}), "first_package": first_pkg})
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER + ".tmp", "w", encoding="utf-8") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=1)
    os.replace(LEDGER + ".tmp", LEDGER)
    pack_note = "照 合装/压缩/包清单.json（sha %s）抄了 %d 包；files 相对 web/public/data/%s" % (
        hashlib.sha256(open(PK, "rb").read()).hexdigest()[:8], got, "；没抄上（包清单里没有或网页上缺文件）：" + "、".join(missing) if missing else "")

# ---------- 第 1 版照旧的四段：rooms、pois、cameras、start（v2 第五节） ----------
FLOOR = {l["id"]: l["floor_z"] for l in plan["levels"]}


def centroid(P):
    a = cx = cy = 0.0
    for i in range(len(P)):
        x0, y0 = P[i]; x1, y1 = P[(i + 1) % len(P)]
        c = x0 * y1 - x1 * y0; a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    if abs(a) < 1e-9:
        return [sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P)]
    return [cx / (3 * a), cy / (3 * a)]


def inpoly(x, y, P):
    c = False
    for i in range(len(P)):
        x1, y1 = P[i]; x2, y2 = P[(i + 1) % len(P)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


rooms_out = []
for r in plan["rooms"]:
    fz = FLOOR[r["level"]]; c = centroid(r["polygon"])
    xs = [p[0] for p in r["polygon"]]; ys = [p[1] for p in r["polygon"]]
    eye = [min(xs) + 0.8, min(ys) + 0.8]
    if not inpoly(eye[0], eye[1], r["polygon"]):
        eye = c
    rooms_out.append({"id": r["id"], "level": r["level"], "name_zh": r["name_zh"], "side": r.get("side"), "polygon": r["polygon"],
                      "area_m2": r["area_m2"], "label_pos": [round(c[0], 3), round(c[1], 3), round(fz + 2.0, 2)],
                      "intro_zh": r.get("notes_zh") or r.get("style_zh", ""), "style_zh": r.get("style_zh"), "floor_finish": r.get("floor_finish"),
                      "wish_ids": r.get("wish_ids", []), "module": r.get("module"),
                      "camera": {"pos": [round(eye[0], 3), round(eye[1], 3), round(fz + 1.6, 2)], "target": [round(c[0], 3), round(c[1], 3), round(fz + 0.9, 2)]}})
od = plan["outdoor"]
pois = []


def poi(pid, name, xy, kind, intro="", z=1.5):
    pois.append({"id": pid, "name_zh": name, "pos": [round(xy[0], 3), round(xy[1], 3), z], "kind": kind, "intro_zh": intro})


poi("POI_GATE", "大门", od["gate"]["center"], "gate", od["gate"].get("style_zh", ""))
# 顶饰按改动 在换（FTN v5/v6），介绍里不写顶上是什么，等导览词对过画面再补
poi("POI_FOUNTAIN", "大喷泉", od["fountain"]["center"], "fountain", "巴洛克三层大喷泉，一圈圈往上收的大理石台，每层沿边的金色青蛙和乌龟往中间喷水", 2.5)
poi("POI_PARKING", "停车场", centroid(od["parking"]["polygon"]), "parking", od["parking"].get("zh", ""))
poi("POI_GARAGE", "车库和设备房", centroid(od["garage"]["polygon"]), "parking", "；".join(od["garage"].get("rooms_zh", [])))
poi("POI_ARRIVAL", "落客广场", centroid(od["arrival_court"]["polygon"]), "garden", od["arrival_court"].get("zh", ""))
poi("POI_PLAYGROUND", "游乐场", centroid(od["playground"]["polygon"]), "playground", od["playground"].get("surface_zh", ""))
for it in od["playground"].get("items", []):
    if "location" in it:
        poi("POI_" + it["id"], it["name_zh"], it["location"], "playground")
cz_json = json.load(open(R + "blender/out/PLAY-coaster.json", encoding="utf-8"))
poi("POI_COASTER", "小小过山车", cz_json["station"]["center"], "coaster", "最高约 %.1f 米，全长 %.0f 米" % (cz_json.get("max_height", 0), cz_json.get("length_m", 0)), 2.0)
poi("POI_ZOO", "小动物园", centroid(od["zoo"]["polygon"]), "zoo")
for pd in od["zoo"].get("paddocks", []):
    poi("POI_" + pd["id"], pd.get("animal_zh", pd["id"]), centroid(pd["polygon"]), "zoo")
poi("POI_POOL", "有鱼的大泳池", centroid(od["fish_pool"]["polygon"]), "pool", od["fish_pool"].get("zh", ""))
if "aquarium" in od["fish_pool"]:
    poi("POI_AQUARIUM", "大鱼缸", centroid(od["fish_pool"]["aquarium"]["polygon"]), "water")
poi("POI_KOI", "锦鲤池", centroid(od["koi_pond"]["polygon"]), "water")
for zn in od["garden"].get("zones", []):
    poi("POI_" + zn["id"], zn["name_zh"], centroid(zn["polygon"]), "garden")
for ex in od.get("extras", []):
    if "location" in ex:
        poi("POI_" + ex["id"], ex["name_zh"], ex["location"], ex.get("kind", "garden"), ex.get("zh", ""), 19.0 if ex.get("kind") == "observatory" else 1.5)
cameras = plan.get("cameras", [])
start = {"overview": {"pos": [82.5, -125, 70], "target": [0, -15, 4]}, "walk": {"pos": [0, -16, 0], "heading_deg": 0, "level": "SITE"},
         "note_zh": "照约定第 1 版第 9 节的例子写，可改"}

for p in packages:
    if p["id"] in BUD5:
        p["budget_mb"] = {"d": BUD5[p["id"]][0], "m": BUD5[p["id"]][1]}

now = datetime.date.today().isoformat()
scene = {
    "contract": "数据约定-v2", "contract_add": "数据约定-v3（加 anim.spins、anim.origins）", "version": now, "generator": "合装/工具/写场景.py", "placeholder": False,
    "plan": "data/master_plan.json", "plan_sha8": hashlib.sha256(open(R + "00-设计/master_plan.json", "rb").read()).hexdigest()[:8],
    "rooms": rooms_out, "pois": pois, "cameras": cameras, "start": start,
    "blocks": blocks, "packages": packages, "packages_note_zh": pack_note, "lightmaps": lightmaps, "lightmaps_note_zh": lm_note,
    "lightmaps_pending": lightmaps_pending, **({"light_mix": light_mix} if light_mix else {}),
    "ground": {"px": {"d": 2048, "m": 1024}, "bounds": plan["site"]["bounds"], "uv_channel": 1,
               "color_space": "srgb", "flip_y": False, "intensity": 12.566, **ground_extra, "files": ground_files,
               "note_zh": "照 烘焙/光照图表.json 的 ground 段填" if ground_files else "烘好后照光照图表填 files"},
    "sun": {"dir": [-0.4, -0.5, -0.77], "cast_shadow": False, "intensity_day": 3.0, "note_zh": "先照约定例子写，按烘焙太阳改"},
    "textures_shared": textures_shared, "anim": anim,
    "notes_zh": ["节点名补了块前缀，约定第 1 版第 5 节的固定名不改；改名表在 合装/分区/改名/",
                 "packages[].files 指 压缩后发布的 models/<包id>.<d|m>.<hash8>.glb（相对 web/public/data/）；未压缩件在 files_raw",
                 "lightmaps 只列网格已对得上的；光照图到了、网格还没换成烘焙版的，放在 lightmaps_pending"],
}
out = R + "合装/scene.json"
with open(out + ".tmp", "w", encoding="utf-8") as f:
    json.dump(scene, f, ensure_ascii=False, indent=1)
os.replace(out + ".tmp", out)
os.chmod(out, 0o644)
print("包", len(packages), "门", len(anim["doors"]), "动物", len(anim["animals"]), "鱼", len(anim["fish"]), "水", len(anim["waters"]),
      "电梯门", len(anim["elevator"]["doors"]), "过山车", anim["coaster"]["cars"], "钟", len(anim["clock_hands"]), "摆", len(anim["pendulums"]), "会转的", len(anim["spins"]), "原点", len(anim["origins"]))

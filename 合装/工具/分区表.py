# -*- coding: utf-8 -*-
"""合装：把 合装/导出/统计/*.json 和 three 读回结果（合装/导出/读回.log，一行一个 JSON）汇成 合装/导出/分区表.md。
预算一栏是约定 v2 2.1 节的 gzip 后数（压缩归后一步）；本表的大小是未压缩原件，只作对照，不拿它判。
用法：nice -n 10 python3 分区表.py"""
import glob
import json
import os

R = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))) + "/"
E = R + "合装/导出/"
plan = json.load(open(R + "00-设计/master_plan.json", encoding="utf-8"))
rooms = {r["id"]: r for r in plan["rooms"]}
st = {}
for f in glob.glob(E + "统计/*.json"):
    j = json.load(open(f, encoding="utf-8"))
    st.setdefault(j["包"], {})[j.get("档", "one")] = j
rb = {}
if os.path.exists(E + "读回.log"):
    for line in open(E + "读回.log", encoding="utf-8"):
        line = line.strip()
        if line.startswith("{"):
            try:
                j = json.loads(line)
                rb[j["文件"]] = j
            except Exception:
                pass
BUD = {"first": "3.0 / 2.0", "facade": "2.5 / 1.0", "out_s": "4.0 / 1.6", "out_w": "1.5 / 0.7", "out_n": "2.5 / 1.0", "out_nw": "1.8 / 0.9"}


def bud(pid):
    if pid in BUD:
        return BUD[pid]
    if pid.startswith("col_"):
        return "0.3"
    if pid.startswith("furn_"):
        a = rooms.get(pid[5:], {}).get("area_m2", 0)
        return "0.3 / 0.15" if a <= 15 else "0.8 / 0.35" if a <= 60 else "1.6 / 0.7"
    if pid.startswith("shell_"):
        return "按层合计"
    return ""


def rbtxt(pid):
    out = []
    for t in ("d", "m"):
        r = rb.get("%s.%s.glb" % (pid, t))
        if r:
            out.append("%s:%s" % (t, "0 报错" if r.get("报错") == 0 else "%d 报错" % r.get("报错")))
    r = rb.get("%s.glb" % pid)
    if r:
        out.append("0 报错" if r.get("报错") == 0 else "%d 报错" % r.get("报错"))
    return " ".join(out) or "没读回"


order = lambda p: (["first", "facade", "out", "col", "shell", "furn"].index(p.split("_")[0]) if p.split("_")[0] in ["first", "facade", "out", "col", "shell", "furn"] else 9, p)
L = ["# 分区表（合装）", "", "大小是未压缩原件（贴图原样嵌着），预算是约定 v2 压缩后 gzip 的数，只作对照。读回 = three 0.188 GLTFLoader 在 node 里读，数报错。", "",
     "| 包 | 层 | 间（面积 m²） | 块 | 三角 桌面 / 手机 | 原件 MB 桌面 / 手机 | 预算 MB 桌面 / 手机 | 读回 |", "|---|---|---|---|---|---|---|---|"]
tot = {"d": 0, "m": 0}
lvsum = {}
for pid in sorted(st, key=order):
    s = st[pid]
    one = s.get("d") or s.get("one") or s.get("m")
    rid = pid.split("_", 1)[1] if pid.startswith(("shell_", "furn_")) else ""
    r = rooms.get(rid, {})
    if pid.startswith("col_"):
        tri = "%d" % one["三角"]; mb = "%.2f" % (one["字节"] / 1e6)
    else:
        tri = " / ".join(str(s[t]["三角"]) if t in s else "—" for t in ("d", "m"))
        mb = " / ".join("%.1f" % (s[t]["字节"] / 1e6) if t in s else "—" for t in ("d", "m"))
        for t in ("d", "m"):
            if t in s:
                tot[t] += s[t]["三角"]
        if pid.startswith("shell_"):
            lv = r.get("level", "?")
            lvsum.setdefault(lv, [0, 0])
            for k, t in enumerate(("d", "m")):
                if t in s:
                    lvsum[lv][k] += s[t]["三角"]
    blk = "+".join(one.get("块", [])) if isinstance(one.get("块"), list) else ""
    L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (pid, r.get("level", ""), ("%s（%s）" % (rid, r.get("area_m2"))) if rid else "", blk, tri, mb, bud(pid), rbtxt(pid)))
L += ["", "合计三角（不含碰撞版、首屏）：桌面 %d，手机 %d。" % (tot["d"], tot["m"]),
      "房壳间片按层合计三角（桌面 / 手机）：" + "；".join("%s %d / %d" % (k, v[0], v[1]) for k, v in sorted(lvsum.items())) + "。"]
open(E + "分区表.md.tmp", "w", encoding="utf-8").write("\n".join(L) + "\n")
os.replace(E + "分区表.md.tmp", E + "分区表.md")
print("包", len(st), "行", len(L))

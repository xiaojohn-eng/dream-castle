# -*- coding: utf-8 -*-
"""下 F1B 第 5 版用的 CC0 模型（Poly Haven，1K），抄一份 FTN 已下好的苔藓石头，写 来源.json。只下文件，不运行任何内容。"""
import json
import os
import shutil
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "r5", "F1B")
UA = {"User-Agent": "asset-fetch/1.0"}
WANT = {"dead_tree_trunk": "倒木", "tree_stump_01": "树桩"}


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()


def main():
    os.makedirs(OUT, exist_ok=True)
    src = []
    for aid, zh in WANT.items():
        d = os.path.join(OUT, aid)
        info = json.loads(get("https://api.polyhaven.com/assets?t=models"))[aid]
        files = json.loads(get("https://api.polyhaven.com/files/" + aid))["gltf"]["1k"]["gltf"]
        os.makedirs(d, exist_ok=True)
        todo = [(os.path.basename(files["url"]), files["url"])]
        todo += [(k, v["url"]) for k, v in files.get("include", {}).items()]
        for rel, url in todo:
            p = os.path.normpath(os.path.join(d, rel))
            assert p.startswith(d + os.sep), rel
            if not os.path.exists(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(get(url))
        src.append({"名字": "%s（%s）" % (aid, zh), "作者": ", ".join(info.get("authors", {})), "许可": "CC0-1.0",
                    "网址": "https://polyhaven.com/a/" + aid, "用在哪": "小森林" + zh})
        print(aid, "好了", len(todo), "个文件")
    s = os.path.join(ROOT, "assets", "r5", "FTN", "rock_moss_set_01")
    d = os.path.join(OUT, "rock_moss_set_01")
    if not os.path.exists(d):
        shutil.copytree(s, d)
    src.append({"名字": "rock_moss_set_01（苔藓石头）", "作者": "Poly Haven", "许可": "CC0-1.0",
                "网址": "https://polyhaven.com/a/rock_moss_set_01", "用在哪": "小森林岩壁和石头（从 assets/r5/FTN 抄）"})
    s = os.path.join(ROOT, "assets", "r5", "RAIN", "扫描叶.jpg")
    if os.path.exists(s):
        pass
    with open(os.path.join(OUT, "来源.json"), "w", encoding="utf-8") as f:
        json.dump(src, f, ensure_ascii=False, indent=1)


main()

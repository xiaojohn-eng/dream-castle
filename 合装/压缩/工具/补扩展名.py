#!/usr/bin/env python3
"""补扩展名.py <模型.glb …> [--只看]   文件里用到了某个扩展（如 webp 图），文件头的 extensionsUsed 却没登记，切块工具就读不进。
只在 extensionsUsed 那一处插进名字（再补几个空格凑整、改两个长度数），别的字节一个不动。印出补了几个。"""
import json, os, sys
def 用到(o, s):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "extensions" and isinstance(v, dict): s.update(v)
            if k != "extras": 用到(v, s)
    elif isinstance(o, list):
        for v in o: 用到(v, s)
    return s
n = 0
for p in [a for a in sys.argv[1:] if a != "--只看"]:
    with open(p, "rb") as f:
        H = f.read(20); L = int.from_bytes(H[12:16], "little"); t = f.read(L); j = json.loads(t)
        缺 = sorted(用到(j, set()) - set(j.get("extensionsUsed", [])))
        if not 缺: continue
        n += len(缺); print("%s 漏登记：%s" % (os.path.basename(p), "、".join(缺)))
        if "--只看" in sys.argv: continue
        rest = f.read()
    if t.count(b'"extensionsUsed":[') != 1: sys.exit("找不准该插在哪，没动：" + p)
    i = t.index(b'"extensionsUsed":[') + len(b'"extensionsUsed":['); 插 = b"".join(b'"%s",' % x.encode() for x in 缺)
    if not j.get("extensionsUsed"): 插 = 插[:-1]
    u = (t[:i] + 插 + t[i:]).rstrip(b" "); u += b" " * (-len(u) % 4)
    k = json.loads(u); k["extensionsUsed"] = [x for x in k["extensionsUsed"] if x not in 缺]
    if k != dict(j, extensionsUsed=j.get("extensionsUsed", [])): sys.exit("补完别的地方变了，没换：" + p)
    with open(p + ".补", "wb") as f: f.write(H[:8] + (20 + len(u) + len(rest)).to_bytes(4, "little") + len(u).to_bytes(4, "little") + H[16:20] + u + rest)
    with open(p + ".补", "rb") as f:                                 # 读回：长度对得上、后面一字不差才换
        h = f.read(20); m = int.from_bytes(h[12:16], "little")
        if f.read(m) != u or f.read() != rest or int.from_bytes(h[8:12], "little") != os.path.getsize(p + ".补"): sys.exit("补坏了，没换：" + p)
    os.replace(p + ".补", p)
print(n)

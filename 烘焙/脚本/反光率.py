# -*- coding: utf-8 -*-
"""反光率.py —— 量一间屋子的东西平均有多白（0 全黑，1 全白）：每个面按真实面积算，颜色取贴图平均。白石头的中庭约八成，木头绿墙的琴房只有三四成。
同样多的光，白屋子拍出来亮得多，所以配光要按它收放。用法：反光率.py <glb> [<glb>…]"""
import io
import json
import struct
import sys

import numpy as np
from PIL import Image

W = np.array([0.2126, 0.7152, 0.0722])
TY = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}


def mat(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * np.array(n.get("scale", (1, 1, 1)))
    m[:3, 3] = n.get("translation", (0, 0, 0))
    return m


def one(p):
    """返回 [(面积, 亮度)]"""
    b = open(p, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    J, B = json.loads(b[20:20 + n]), b[28 + n:]
    V = J["bufferViews"]

    def acc(i):
        a = J["accessors"][i]
        v, t, k = V[a["bufferView"]], TY[a["componentType"]], {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        o, st = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride") or np.dtype(t).itemsize * k
        if st == np.dtype(t).itemsize * k:
            return np.frombuffer(B, t, a["count"] * k, o).reshape(-1, k)
        return np.stack([np.frombuffer(B, t, k, o + st * j) for j in range(a["count"])])

    tex, out, lum = {}, [], {}
    for i, m in enumerate(J.get("materials", [])):
        q = m.get("pbrMetallicRoughness", {})
        c = np.array(q.get("baseColorFactor", (1, 1, 1, 1))[:3], float)
        if "baseColorTexture" in q:
            s = J["textures"][q["baseColorTexture"]["index"]]
            s = s.get("source", (s.get("extensions", {}).get("EXT_texture_webp") or {}).get("source"))
            if s is not None:
                if s not in tex:
                    v = V[J["images"][s]["bufferView"]]
                    o = v.get("byteOffset", 0)
                    im = Image.open(io.BytesIO(B[o:o + v["byteLength"]])).convert("RGB")
                    im.thumbnail((64, 64))
                    tex[s] = ((np.asarray(im) / 255.0) ** 2.2).reshape(-1, 3).mean(0)
                c = c * tex[s]
        lum[i] = None if m.get("alphaMode") == "BLEND" or "KHR_materials_transmission" in m.get("extensions", {}) else float(c @ W)

    def walk(i, M):
        d = J["nodes"][i]
        M = M @ mat(d)
        if "mesh" in d:
            for g in J["meshes"][d["mesh"]]["primitives"]:
                y = lum.get(g.get("material"))
                if y is None or "x_lm" not in (d.get("extras") or {}):
                    continue
                q = acc(g["attributes"]["POSITION"]).astype(float) @ M[:3, :3].T
                t = acc(g["indices"]).reshape(-1, 3).astype(int) if "indices" in g else np.arange(len(q)).reshape(-1, 3)
                out.append((float(np.linalg.norm(np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]), axis=1).sum() / 2), y))
        for k in d.get("children", []):
            walk(k, M)
    for i in J["scenes"][J.get("scene", 0)]["nodes"]:
        walk(i, np.eye(4))
    return out


def white(paths):
    L = [x for p in paths for x in one(p)]
    s = sum(a for a, _ in L)
    return sum(a * y for a, y in L) / s if s else 0.5


if __name__ == "__main__":
    print(round(white(sys.argv[1:]), 3))

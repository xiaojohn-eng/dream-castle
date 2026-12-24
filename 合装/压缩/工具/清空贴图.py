"""把模型件里「图已经不在、引用还留着」的空贴图引用删掉。只改给它的那个文件（工作夹里的副本）。
用法：清空贴图.py <件.glb>   印出删了几处；底色、自发光缺图就退出 3，不动文件。
做模型时手机件有意不带法线、粗糙、阴影图，偶尔忘删引用，切块工具读到会报错。"""
import json, os, struct, sys

OK = {"occlusionTexture", "normalTexture", "metallicRoughnessTexture"}


def clean(path):
    with open(path, "rb") as h:
        head = h.read(12)
        n, kind = struct.unpack("<II", h.read(8))
        assert head[:4] == b"glTF" and kind == 0x4E4F534A, path
        j = json.loads(h.read(n))
        rest = h.read()
    imgs, texs = len(j.get("images", [])), j.get("textures", [])

    def src(t):
        for e in t.get("extensions", {}).values():
            if isinstance(e, dict) and isinstance(e.get("source"), int):
                return e["source"]
        return t.get("source")

    bad = {k for k, t in enumerate(texs) if not isinstance(src(t), int) or src(t) >= imgs}
    done, stop = [], []

    def walk(o, name):
        for k in list(o):
            v = o[k]
            if isinstance(v, dict):
                if k.endswith("Texture") and v.get("index") in bad:
                    (done if k in OK else stop).append(name + " " + k)
                    if k in OK:
                        del o[k]
                        continue
                walk(v, name)

    for m in j.get("materials", []):
        walk(m, m.get("name", "?"))
    if stop:
        print("缺的是要紧的图，没动：", "、".join(stop))
        return 3
    if done:
        b = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode()
        b += b" " * (-len(b) % 4)
        with open(path + ".tmp", "wb") as h:
            h.write(head[:8] + struct.pack("<I", 20 + len(b) + len(rest)) + struct.pack("<II", len(b), kind) + b + rest)
        os.replace(path + ".tmp", path)
    print(len(done))
    return 0


if __name__ == "__main__":
    sys.exit(clean(sys.argv[1]))

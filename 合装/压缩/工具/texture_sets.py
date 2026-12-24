# 全场贴图去重统计：读各块 glb（只读），按图片内容 sha256 去重，数「张」和「套」。
# 一套 = 一个材质用到的那组贴图（底色、法线、粗糙金属、AO、自发光等）；几块用同一组图算一套。
# 用法（项目根下）：python3 合装/压缩/工具/texture_sets.py
import hashlib
import json
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
SRC = os.path.join(ROOT, 'blender', 'out')
OUT = os.path.join(ROOT, '合装', '压缩', 'stats', '全场贴图去重.json')
BLOCKS = ['SHELL_A', 'SHELL_B', 'PLAY', 'FTN', 'ATR', 'KID', 'F1C', 'SITE_A', 'ZOO']


def read_glb(p):
    with open(p, 'rb') as f:
        data = f.read()
    magic, ver, length = struct.unpack_from('<4sII', data, 0)
    assert magic == b'glTF', p
    off, js, binc = 12, None, b''
    while off < length:
        clen, ctype = struct.unpack_from('<I4s', data, off)
        chunk = data[off + 8: off + 8 + clen]
        if ctype == b'JSON':
            js = json.loads(chunk)
        elif ctype == b'BIN\x00':
            binc = chunk
        off += 8 + clen
    return js, binc


def tex_refs(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, dict) and 'index' in v and k.lower().endswith('texture'):
                out.append((k, v['index']))
            tex_refs(v, out)
    elif isinstance(obj, list):
        for v in obj:
            tex_refs(v, out)


def image_of_texture(t):
    if 'source' in t:
        return t['source']
    for ext in (t.get('extensions') or {}).values():
        if 'source' in ext:
            return ext['source']
    return None


all_imgs, all_sets, per = {}, {}, {}
for b in BLOCKS:
    js, binc = read_glb(os.path.join(SRC, f'{b}.glb'))
    bvs = js.get('bufferViews', [])
    img_hash = []
    for im in js.get('images', []):
        if 'bufferView' in im:
            bv = bvs[im['bufferView']]
            raw = binc[bv.get('byteOffset', 0): bv.get('byteOffset', 0) + bv['byteLength']]
        else:
            raw = (im.get('uri') or '').encode()
        h = hashlib.sha256(raw).hexdigest()[:16]
        img_hash.append(h)
        all_imgs.setdefault(h, {'bytes': len(raw), 'mime': im.get('mimeType'), 'blocks': set(), 'name': im.get('name')})['blocks'].add(b)
    sets = set()
    for m in js.get('materials', []):
        refs = []
        tex_refs(m, refs)
        hs = sorted({img_hash[image_of_texture(js['textures'][i])] for _, i in refs if image_of_texture(js['textures'][i]) is not None})
        if hs:
            key = '+'.join(hs)
            sets.add(key)
            all_sets.setdefault(key, {'blocks': set(), 'material': m.get('name'), 'images': len(hs)})['blocks'].add(b)
    per[b] = {'images': len(set(img_hash)), 'sets': len(sets), 'materials': len(js.get('materials', [])),
              'imageMB': round(sum(all_imgs[h]['bytes'] for h in set(img_hash)) / 1e6, 1)}

shared_sets = sum(1 for s in all_sets.values() if len(s['blocks']) > 1)
res = {
    'blocks': per,
    'unique_images': len(all_imgs),
    'unique_images_MB': round(sum(v['bytes'] for v in all_imgs.values()) / 1e6, 1),
    'sum_images_per_block': sum(p['images'] for p in per.values()),
    'unique_sets': len(all_sets),
    'sum_sets_per_block': sum(p['sets'] for p in per.values()),
    'sets_shared_by_2plus_blocks': shared_sets,
    'single_image_sets': sum(1 for s in all_sets.values() if s['images'] == 1),
    'top_shared_sets': sorted(({'material': s['material'], 'blocks': sorted(s['blocks'])} for s in all_sets.values() if len(s['blocks']) > 1), key=lambda x: -len(x['blocks']))[:15],
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'top_shared_sets'}, ensure_ascii=False, indent=1))
sys.exit(0)

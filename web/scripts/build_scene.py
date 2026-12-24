# 网页构建第 1 步：把 合装/scene.json 拷成 web/public/data/scene.json，再写 versions.json。
# scene.json 只有一个来源，就是 合装/scene.json（合装那边一家写）。这里直接用它的 files、uses_tex、lightmaps，
# 只给相对路径加 data/ 前缀；不再自己读压缩包清单和光照图表。lightmaps_pending 原样带着，网页不用。
# 另加网页要的：levels（剖切高度 = 楼面 + 1.6）、site、sources；去掉网页用不到的 *_raw 字段（未压缩件的路径和大小）。
# 用法（项目根下）：python3 web/scripts/build_scene.py
import datetime
import hashlib
import json
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PUBD = os.path.join(ROOT, 'web', 'public', 'data')
SRC = os.path.join(ROOT, '合装', 'scene.json')
ANIMSRC = [os.path.join(ROOT, '合装', '导出', 'anim'), os.path.join(ROOT, '合装', '导出', '动画')]
h8 = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()[:8]
pre = lambda v: v if (not isinstance(v, str) or v.startswith('data/')) else 'data/' + v
notes, missing = [], []

scene = json.load(open(SRC, encoding='utf-8'))
plan = json.load(open(os.path.join(ROOT, '00-设计', 'master_plan.json'), encoding='utf-8'))


def fix_files(obj, label):
    fs = obj.get('files') or {}
    obj['files'] = {k: pre(v) for k, v in fs.items()}
    for k, v in obj['files'].items():
        if not os.path.exists(os.path.join(ROOT, 'web', 'public', v)):
            missing.append(f'{label}.{k}')


# ---------- 包 ----------
for p in scene['packages']:
    fix_files(p, p['id'])
    for k in [k for k in p if k.endswith('_raw')]:
        del p[k]
tex_bad = [p['id'] for p in scene['packages'] if not isinstance(p.get('uses_tex', []), list) or any(not str(t).startswith('tex_') for t in p.get('uses_tex', []))]
notes.append(f'包 {len(scene["packages"])} 个，文件缺 {len(missing)} 个；uses_tex 不是 tex_ 号的包 {len(tex_bad)} 个')
for t in scene.get('textures_shared') or []:
    fix_files(t, t.get('id', 'tex'))

# ---------- 光照图（照抄；只挂 lightmaps 段里的，pending 不挂） ----------
for l in scene.get('lightmaps') or []:
    fix_files(l, l['id'])
    if l.get('lamp'):  # 分两层的，灯光层也是一张图
        fix_files(l['lamp'], l['id'] + '.lamp')
        l['lamp'].pop('bake', None)
if scene.get('ground'):
    scene['ground']['files'] = {k: pre(v) for k, v in (scene['ground'].get('files') or {}).items()}
hung = sorted({i for p in scene['packages'] for i in (p.get('lightmaps') or [])})
notes.append(f"光照图 {len(scene.get('lightmaps') or [])} 张挂上（{'、'.join(hung) or '无'}），待挂 {len(scene.get('lightmaps_pending') or [])} 张")

# ---------- 网页那份不带本机路径 ----------
# lightmaps_pending 网页不用，整段不带；光照图行里的 bake 段（烘焙记录，含本机上的 exr 路径）也不带；
# 其余字段里只要值是本机绝对路径，删掉这个键并记下来。
import re as _re
pend = len(scene.pop('lightmaps_pending', None) or [])
for l in scene.get('lightmaps') or []:
    l.pop('bake', None)
_abs = _re.compile(r'(/home/|/Users/|[A-Z]:\\)')
stripped = []


def _strip(o, path):
    if isinstance(o, dict):
        for k in list(o):
            v = o[k]
            if isinstance(v, str) and _abs.search(v):
                del o[k]; stripped.append(path + '.' + k)
            else:
                _strip(v, path + '.' + k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            _strip(v, f'{path}[{i}]')


_strip(scene, '')
if pend or stripped:
    notes.append(f'网页那份去掉 lightmaps_pending {pend} 行、带本机路径的键 {len(stripped)} 个' + (f"（例 {stripped[0]}）" if stripped else ''))

# ---------- 动画数据文件（过山车） ----------
cf = (scene.get('anim') or {}).get('coaster', {}).get('file')
if cf:
    name = os.path.basename(cf)
    dst = os.path.join(PUBD, 'anim', name)
    src = next((os.path.join(d, name) for d in ANIMSRC if os.path.exists(os.path.join(d, name))), None)
    if src:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        os.chmod(dst, 0o644)
    if not os.path.exists(dst):
        missing.append(f'过山车数据 {name}')
    scene['anim']['coaster']['file'] = 'data/anim/' + name

# ---------- 楼层（剖切高度 = 楼面 + 1.6）、场地 ----------
scene['levels'] = [{'id': l['id'], 'name_zh': l['name_zh'], 'floor_z': l['floor_z'], 'ceiling_z': l.get('ceiling_z'),
                    'cut_z': round(l['floor_z'] + 1.6, 2)} for l in plan['levels']]
scene['site'] = plan.get('site')
scene['placeholder'] = False
scene['built_at'] = datetime.date.today().isoformat()
scene['sources'] = {'合装/scene.json': h8(SRC)}

if missing:  # 指的文件不全就不覆盖网页那份，免得网页指空
    print('[场景]', '；'.join(notes))
    print('[场景] 不过：scene.json 指的文件在 web/public 下没有：', '、'.join(missing[:20]), f'（共 {len(missing)} 个）。没有覆盖 web/public/data/scene.json；合装重填 files 后再构建')
    sys.exit(1)
dst = os.path.join(PUBD, 'scene.json')
with open(dst + '.new', 'w', encoding='utf-8') as f:
    json.dump(scene, f, ensure_ascii=False, separators=(',', ':'))
json.load(open(dst + '.new', encoding='utf-8'))
os.replace(dst + '.new', dst)
os.chmod(dst, 0o644)

# ---------- 版本 ----------
ver = {
    'built_at': scene['built_at'],
    'blocks': scene.get('blocks', []),
    'sources': {**scene['sources'], '00-设计/master_plan.json': h8(os.path.join(ROOT, '00-设计', 'master_plan.json'))},
    'packages': {p['id']: p.get('sha8') for p in scene['packages']},
    'lightmaps': {l['id']: l.get('files') for l in scene.get('lightmaps') or []},
}
dst = os.path.join(PUBD, 'versions.json')
with open(dst + '.new', 'w', encoding='utf-8') as f:
    json.dump(ver, f, ensure_ascii=False, indent=1)
json.load(open(dst + '.new', encoding='utf-8'))
os.replace(dst + '.new', dst)
os.chmod(dst, 0o644)
print('[场景]', '；'.join(notes))
if missing:
    print('[场景] 不过：scene.json 指的文件在 web/public 下没有：', '、'.join(missing[:20]), f'（共 {len(missing)} 个）。合装重填 files 后再构建')
sys.exit(1 if missing else 0)

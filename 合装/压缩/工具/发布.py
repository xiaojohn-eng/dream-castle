# 压后的包按约定 v2 命名、算 gzip、对预算，拷进上线目录（权限 644）；可选把跨包共用的贴图抽成外部 .ktx2。
# 用法：python3 发布.py <压后目录> <清单输出.json> [--publish <web/public/data/models>] [--tex <共用贴图输出目录>] [--only 包id,...]
#   压后目录里的文件名：<包id>.d.glb / <包id>.m.glb（碰撞版 <包id>.glb，只有一档）
#   --tex 给了才抽共用贴图：出现在 ≥2 个包里的同一张 KTX2，写成 <sha8>.<d|m>.ktx2，glb 里改成外部引用 ../tex/<sha8>.<d|m>.ktx2
import gzip, hashlib, json, os, re, shutil, struct, sys

ROOT = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../..")))
args = sys.argv[1:]
def opt(k):
    if k in args:
        i = args.index(k); v = args[i + 1]; del args[i:i + 2]; return v
    return None
PUB = opt('--publish'); TEX = opt('--tex'); ONLY = opt('--only')
SRC, OUTJ = args[0], args[1]

plan = json.load(open(os.path.join(ROOT, '00-设计/master_plan.json'), encoding='utf-8'))
AREA = {r['id']: r['area_m2'] for r in plan['rooms']}
LEVEL = {r['id']: r['level'] for r in plan['rooms']}
FIX = {'first': (3.0, 2.0), 'facade': (2.5, 1.0), 'out_s': (4.0, 1.6), 'out_w': (1.5, 0.7), 'out_n': (2.5, 1.0), 'out_nw': (1.8, 0.9)}

# 预算重分配：孩子房家具加、二层房壳减
WAIVER = {
    'furn_F2_KID': ((1.5, 0.46), '、两次批：孩子房壁画、彩画图集不压，光照 UV 版多一套 UV；从 F2 房壳共挪 0.7 / 0.10。再批手机 +0.01（共用贴图记账放宽）'),
    # B「共用贴图记账放宽」：这几包自己不大，超的是首用共用贴图（别的房间也在用）按约定记在它头上
    'furn_F1_DINING': ((2.05, 0.7), '共用贴图记账放宽，桌面 +0.45'),
    'furn_F1_FOYER': ((1.06, 0.37), '共用贴图记账放宽，+0.26 / +0.02'),
    'furn_F2_RAIN': ((1.88, 0.74), '共用贴图记账放宽，+0.28 / +0.04'),
}
def budget(pid):
    pid = pid[:-3] if pid.endswith('.lm') else pid  # 带光照 UV 的 .lm 包和原包同一个预算
    if pid in WAIVER: return WAIVER[pid][0]
    if pid in FIX: return FIX[pid]
    if pid.startswith('col_'): return (0.3, 0.3)
    if pid.startswith('furn_'):
        a = AREA.get(pid[5:])
        if a is None: return (None, None)
        return (0.3, 0.15) if a <= 15 else (0.8, 0.35) if a <= 60 else (1.6, 0.7)
    if pid.startswith('shell_'):
        return (None, None)  # 按层合计判，见下
    return (None, None)

def read_glb(p):
    b = open(p, 'rb').read()
    jl = struct.unpack_from('<I', b, 12)[0]
    js = json.loads(b[20:20 + jl])
    off = 20 + jl; binc = b''
    if off < len(b):
        cl, ct = struct.unpack_from('<I4s', b, off); binc = b[off + 8: off + 8 + cl]
    return js, binc

def write_glb(js, binc):
    j = json.dumps(js, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    j += b' ' * ((4 - len(j) % 4) % 4)
    binc += b'\0' * ((4 - len(binc) % 4) % 4)
    total = 12 + 8 + len(j) + (8 + len(binc) if binc else 0)
    out = struct.pack('<4sII', b'glTF', 2, total) + struct.pack('<I4s', len(j), b'JSON') + j
    if binc: out += struct.pack('<I4s', len(binc), b'BIN\0') + binc
    return out

def image_bytes(js, binc, im):
    bv = js['bufferViews'][im['bufferView']]
    o = bv.get('byteOffset', 0); return binc[o:o + bv['byteLength']]

def prune_lights(js):
    """删掉没有节点引用的 KHR_lights_punctual 灯定义，节点上的灯号重排。返回（原定义数，删后定义数，节点用的灯数）。"""
    ext = (js.get('extensions') or {}).get('KHR_lights_punctual')
    if not ext: return 0, 0, 0
    lights = ext.get('lights', [])
    users = [n for n in js.get('nodes', []) if 'KHR_lights_punctual' in (n.get('extensions') or {})]
    used = sorted({n['extensions']['KHR_lights_punctual']['light'] for n in users})
    remap = {old: new for new, old in enumerate(used)}
    ext['lights'] = [lights[i] for i in used]
    for n in users: n['extensions']['KHR_lights_punctual']['light'] = remap[n['extensions']['KHR_lights_punctual']['light']]
    if not ext['lights']:  # 一盏都不用：扩展整个摘掉
        del js['extensions']['KHR_lights_punctual']
        if not js['extensions']: del js['extensions']
        for k in ('extensionsUsed', 'extensionsRequired'):
            if k in js: js[k] = [e for e in js[k] if e != 'KHR_lights_punctual'] or None
            if k in js and js[k] is None: del js[k]
    return len(lights), len(ext['lights']), len(used)

def externalize(js, binc, shared, tier):
    """把 shared（sha 全长 -> sha8）里的图改成外部引用，压紧 BIN（GLB 的 buffer 0）。"""
    drop = set()
    for im in js.get('images', []):
        if 'bufferView' not in im: continue
        h = hashlib.sha256(image_bytes(js, binc, im)).hexdigest()
        if h in shared:
            drop.add(im['bufferView'])
            del im['bufferView']; im.pop('mimeType', None)
            im['uri'] = f'../tex/{h[:8]}.{tier}.ktx2'
    if not drop: return js, binc, 0
    # 留下的区段：buffer 0 上的普通 bufferView，和 meshopt 扩展指向 buffer 0 的压缩区段
    ranges = []
    for i, bv in enumerate(js['bufferViews']):
        if i in drop: continue
        if bv.get('buffer', 0) == 0: ranges.append((bv.get('byteOffset', 0), bv['byteLength']))
        e = (bv.get('extensions') or {}).get('EXT_meshopt_compression')
        if e and e.get('buffer', 0) == 0: ranges.append((e.get('byteOffset', 0), e['byteLength']))
    ranges = sorted(set(ranges))
    newbin = bytearray(); remap = {}
    for o, l in ranges:
        if (o, l) in remap: continue
        newbin += b'\0' * ((16 - len(newbin) % 16) % 16)
        remap[(o, l)] = len(newbin); newbin += binc[o:o + l]
    for i, bv in enumerate(js['bufferViews']):
        if i in drop:  # 留个 4 字节空壳，不重排索引（没人引用它）
            bv['buffer'] = 0; bv['byteOffset'] = 0; bv['byteLength'] = 4; bv.pop('extensions', None); continue
        if bv.get('buffer', 0) == 0: bv['byteOffset'] = remap[(bv.get('byteOffset', 0), bv['byteLength'])]
        e = (bv.get('extensions') or {}).get('EXT_meshopt_compression')
        if e and e.get('buffer', 0) == 0: e['byteOffset'] = remap[(e.get('byteOffset', 0), e['byteLength'])]
    saved = len(binc) - len(newbin)
    js['buffers'][0]['byteLength'] = len(newbin)
    return js, bytes(newbin), saved

files = sorted(f for f in os.listdir(SRC) if f.endswith('.glb'))
pk = []
for f in files:
    m = re.match(r'^(.+?)(?:\.(d|m))?\.glb$', f)
    pid, tier = m.group(1), m.group(2) or 'c'
    if ONLY and pid not in ONLY.split(','): continue
    pk.append((pid, tier, os.path.join(SRC, f)))

# 共用贴图：同一档里出现在 ≥2 个包的同一张图
shared = {'d': {}, 'm': {}}
if TEX:
    use = {}
    for pid, tier, p in pk:
        if tier == 'c': continue
        js, binc = read_glb(p)
        for im in js.get('images', []):
            if 'bufferView' not in im: continue
            raw = image_bytes(js, binc, im); h = hashlib.sha256(raw).hexdigest()
            use.setdefault((tier, h), {'pk': [], 'bytes': len(raw), 'raw': None})
            if pid not in use[(tier, h)]['pk']: use[(tier, h)]['pk'].append(pid)
            if len(use[(tier, h)]['pk']) >= 2 and use[(tier, h)]['raw'] is None: use[(tier, h)]['raw'] = raw
    os.makedirs(TEX, exist_ok=True)
    for (tier, h), u in use.items():
        if len(u['pk']) >= 2:
            shared[tier][h] = u
            dst = os.path.join(TEX, f'{h[:8]}.{tier}.ktx2')
            with open(dst + '.part', 'wb') as fo: fo.write(u['raw'])
            os.replace(dst + '.part', dst); os.chmod(dst, 0o644)

out = {'made_by': '合装/压缩/工具/发布.py', 'packages': {}, 'textures_shared': {}}
if PUB: os.makedirs(PUB, exist_ok=True)
for pid, tier, p in pk:
    js, binc = read_glb(p)
    lt_before, lt_after, lt_used = prune_lights(js)
    assert lt_after == lt_used, f'{p} 灯数对不上：定义 {lt_after}，节点用 {lt_used}'
    uses = []
    if TEX and tier != 'c':
        sh = {h: u for h, u in shared[tier].items()}
        js, binc, saved = externalize(js, binc, sh, tier)
        uses = sorted({im['uri'].split('/')[-1].split('.')[0] for im in js.get('images', []) if 'uri' in im})
    data = write_glb(js, binc)
    sha8 = hashlib.sha256(data).hexdigest()[:8]
    name = f'{pid}.{sha8}.glb' if tier == 'c' else f'{pid}.{tier}.{sha8}.glb'
    gz = len(gzip.compress(data, 6))
    e = out['packages'].setdefault(pid, {'files': {}, 'bytes': {}, 'gz_bytes': {}, 'sha8': {}, 'uses_tex': {}})
    e['files'][tier] = f'models/{name}'; e['bytes'][tier] = len(data); e['gz_bytes'][tier] = gz; e['sha8'][tier] = sha8
    if uses: e['uses_tex'][tier] = [f'tex_{u}' for u in uses]
    e.setdefault('lights', {})[tier] = {'defined_before': lt_before, 'defined': lt_after, 'used_by_nodes': lt_used}
    b = budget(pid); e['budget_mb'] = {'d': b[0], 'm': b[1]} if tier != 'c' else {'c': b[0]}
    if pid.startswith('furn_') or pid.startswith('shell_'):
        r = pid.split('_', 1)[1]; r = r[:-3] if r.endswith('.lm') else r; e['room'] = r; e['level'] = LEVEL.get(r); e['area_m2'] = AREA.get(r)
    if PUB:
        dst = os.path.join(PUB, name)
        with open(dst + '.part', 'wb') as fo: fo.write(data)
        os.replace(dst + '.part', dst); os.chmod(dst, 0o644)
for tier in ('d', 'm'):
    for h, u in shared[tier].items():
        tid = f'tex_{h[:8]}'
        t = out['textures_shared'].setdefault(tid, {'files': {}, 'bytes': {}, 'packages': {}})
        t['files'][tier] = f'tex/{h[:8]}.{tier}.ktx2'; t['bytes'][tier] = u['bytes']; t['packages'][tier] = u['pk']

# 判预算：gzip 后；共用贴图算进第一个用到它的包（按下载顺序 first → facade → out → shell → furn → col）
ORDER = lambda pid: (0 if pid == 'first' else 1 if pid == 'facade' else 2 if pid.startswith('out_') else 3 if pid.startswith('shell_') else 4 if pid.startswith('furn_') else 5, pid)
for tier in ('d', 'm'):
    charged = set()
    # 有 .lm 版的原包网页不下（scene.json 指向 .lm 版），共用贴图不记在它头上，先记 .lm 版
    def order2(pid):
        k = ORDER(pid[:-3] if pid.endswith('.lm') else pid)
        return (k[0], k[1], 0 if pid.endswith('.lm') else 1)
    for pid in sorted(out['packages'], key=order2):
        e = out['packages'][pid]
        if tier not in e['gz_bytes']: continue
        if pid + '.lm' in out['packages']: e.setdefault('replaced_by', pid + '.lm')
        extra = 0
        for tid in e['uses_tex'].get(tier, []):
            if tid not in charged:
                charged.add(tid); extra += out['textures_shared'][tid]['bytes'][tier]
        e.setdefault('gz_with_tex', {})[tier] = e['gz_bytes'][tier] + extra
        bud = e['budget_mb'].get(tier)
        e.setdefault('verdict', {})[tier] = None if bud is None else ('过' if e['gz_with_tex'][tier] <= bud * 1e6 else f"超 {(e['gz_with_tex'][tier] - bud * 1e6) / 1e6:.2f}")
# 房壳按层合计
shells = {}
for pid, e in out['packages'].items():
    if pid.startswith('shell_') and pid + '.lm' not in out['packages']:  # 有 .lm 版的，按 .lm 版算（网页用它）
        lv = e.get('level') or '?'
        for tier in ('d', 'm'):
            if tier in e.get('gz_with_tex', {}): shells.setdefault(lv, {}).setdefault(tier, 0); shells[lv][tier] += e['gz_with_tex'][tier]
SHB = {'F1': (2.5, 1.0), 'F2': (1.8, 0.90), 'RF': (1.2, 0.5)}  # F2 照重分配附表 v2 从 2.5/1.0 减
for pid, (b, why) in WAIVER.items():
    for p2 in (pid, pid + '.lm'):
        if p2 in out['packages']: out['packages'][p2]['budget_waiver_zh'] = why
out['shell_levels'] = {lv: {t: {'gz': v, 'budget_mb': SHB.get(lv, (None, None))[0 if t == 'd' else 1]} for t, v in d.items()} for lv, d in shells.items()}
for lv, d in out['shell_levels'].items():
    for t, x in d.items():
        if x['budget_mb'] is not None:
            x['verdict'] = '过' if x['gz'] <= x['budget_mb'] * 1e6 else f"超 {(x['gz'] - x['budget_mb'] * 1e6) / 1e6:.2f}"
with open(OUTJ + '.part', 'w', encoding='utf-8') as fo: json.dump(out, fo, ensure_ascii=False, indent=1)
os.replace(OUTJ + '.part', OUTJ)
n_over = sum(1 for e in out['packages'].values() for v in e.get('verdict', {}).values() if v and v.startswith('超'))
n_over += sum(1 for d in out['shell_levels'].values() for x in d.values() if str(x.get('verdict', '')).startswith('超'))
print(f'包 {len(out["packages"])} 个，共用贴图 {len(out["textures_shared"])} 张，超预算 {n_over} 档次')

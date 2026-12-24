# 用法：python 打包.py 做 小人 [道具 …]   → 合成、调响度、压成 mp3，放 _原料/成品/
#       python 打包.py 合              → 拼成几个大包，写 目录.js、来源.json、量数.json
import sys, os, json, hashlib, importlib, subprocess, concurrent.futures as cf
from 音 import *
ME = os.path.join(H, '..'); FIN = os.path.join(RAW, '成品'); PUB = os.path.abspath(os.path.join(ME, '..', '..', '..', 'public', 'media', 'game', '声音')); os.makedirs(FIN, exist_ok=True); os.makedirs(PUB, exist_ok=True)
PRE = 0.12  # 循环声前后各多留这么长（内容首尾相接），压缩带来的错位就不影响接缝
GROUPS = ['小人', '界面', '道具', '水', '乐器', '游乐场', '动物', '更多', '小曲', '音乐']


def enc(x, path, br):
    x = np.atleast_2d(x); p = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', str(len(x)), '-i', '-', '-map_metadata', '-1', '-id3v2_version', '0', '-c:a', 'libmp3lame', '-b:a', f'{br}k', '-compression_level', '0', path], input=x.T.astype(np.float32).tobytes(), capture_output=True); assert p.returncode == 0, p.stderr


def head(x, th=0.004):
    a = np.abs(np.atleast_2d(x)).max(0); i = np.argmax(a > th * a.max()); return i / SR


def seam(yy, n):
    """接缝有没有咔嗒：照模块的办法真的接一次（换三个起点，防解码错位），看接缝 ±3 毫秒里 1500 Hz 以上的尖头，和整圈里别处最响的尖头比。小于 1 就听不出"""
    w = 0
    for t0 in (0.05, PRE * 0.6, 0.1):
        a = N(t0); z = np.concatenate([yy[:, a:a + n], yy[:, a:a + n]], 1).mean(0); h = np.abs(shape(z, bp(1500, None, 4))); k = N(0.003); w = max(w, h[n - k:n + k].max() / max(np.percentile(np.concatenate([h[N(0.1):n - 2 * k], h[n + 2 * k:-N(0.1)]]), 99.9), 0.0007))
    return round(float(w), 2)


def one(job):
    name, x, m = job; p = os.path.join(FIN, name + '.mp3'); loop = m.get('loop'); kind = m.get('kind', 'sfx'); x = np.asarray(x)
    if not loop and kind != 'note': i = max(0, int(head(x) * SR) - N(0.001)); x = x[..., i:]
    if m.get('gain') is not None: x = x * m['gain']
    elif loop: n = x.shape[-1]; k = min(n, N(4)); x = level(np.concatenate([x[..., -k:], x, x[..., :k]], -1), m.get('lufs', -16), 0.8, 'music')[..., k:k + n]  # 两头多带一段再压，首尾压得一样，接缝才平
    else: x = level(x, m.get('lufs', -16))
    L = x.shape[-1] / SR
    if loop: k = N(PRE); x = np.concatenate([x[..., -k:], x, x[..., :k]], -1)
    enc(x, p, m.get('br', 48)); y = load(p, ch=np.atleast_2d(x).shape[0]); b = os.path.getsize(p); q = {'秒': round(L, 6), '字节': b, '峰值': round(float(tpeak(y)), 2), '循环': bool(loop)}
    if loop:
        yy = np.atleast_2d(y); n = int(round(L * SR)); a = N(PRE); seg = yy[:, a:a + n]; q['响度'] = round(float(lufs(np.concatenate([seg, seg], 1))), 1)
        q['接缝'] = seam(yy, n)
    else: q['响度'] = round(float(loud(y)), 1); q['空白毫秒'] = round(head(y, 0.01) * 1000, 1)
    return name, {**{k: v for k, v in m.items() if k in ('src', 'root', 'inst', 'kind', 'vol', 'far')}, **q}


def make(g):
    mod = importlib.import_module('做_' + g); jobs = [(n, x, dict(mod.META.get(n, {}) if hasattr(mod, 'META') else {})) for n, x in mod.OUT.items()] + [(n, x, {**(mod.META.get(n, {}) if hasattr(mod, 'META') else {}), 'loop': 1}) for n, x in mod.LOOP.items()]
    with cf.ThreadPoolExecutor(2) as ex: r = dict(ex.map(one, jobs))
    json.dump(r, open(os.path.join(FIN, g + '.json'), 'w'), ensure_ascii=False, indent=0); print(g, len(r), '个', sum(v['字节'] for v in r.values()) // 1024, 'KB')
    for n, v in r.items():
        bad = []
        if v['峰值'] > -0.3: bad.append('快破音')
        if v.get('空白毫秒', 0) > 30 and v.get('kind') != 'note': bad.append('开头空白长')
        if v.get('接缝', 0) > 1.2: bad.append('接缝')
        if v.get('kind') is None and abs(v['响度'] + 16) > 3: bad.append('响度')
        if bad: print('  ', n, bad, {k: v[k] for k in ('响度', '峰值', '空白毫秒', '接缝') if k in v})


if __name__ == '__main__':
    if sys.argv[1] == '做':
        for g in sys.argv[2:]: make(g)
    else:
        from 目录表 import build; build(FIN, PUB, ME, PRE)

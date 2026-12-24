# 小作曲台：谱是一行行「音名:拍数」，用采样弹出来，首尾相接（尾音和回声绕回开头）
from 音 import *
import glob
SEMI = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
_c = {}


def midi(n): k = 1 + (n[1] in '#b'); return 12 * (int(n[k:]) + 1) + SEMI[n[0]] + (0 if k == 1 else 1 if n[1] == '#' else -1)


def bank(inst):
    """乐器 → [(真音高, 声音)]；用量过音高的成品采样，长笛和拨弦直接读原料"""
    if inst in _c: return _c[inst]
    d = json_load(); a = []
    for n, v in d.items():
        if v.get('inst') == inst: a.append((v['root'], load(n + '.mp3', '成品')))
    if not a:
        import os as _o; _o.environ['只要工具'] = '1'
        from 做_乐器 import f0, nominal, octave, onset
        for p in sorted(glob.glob(os.path.join(RAW, '乐器', inst + '_*.wav'))):
            x = load(p); m = nominal(os.path.basename(p)[len(inst) + 1:-4]); m += octave(x, m); x = x[onset(x):][:N(3.2)]; r = f0(x, m, *((0.3, 1.6) if inst == '长笛' else (0.05, 0.5))); a.append((r, x * 10 ** ((-18 - loud(x)) / 20)))
    a.sort(key=lambda t: t[0]); _c[inst] = a; return a


def json_load():
    import json
    return json.load(open(os.path.join(RAW, '成品', '乐器.json')))


def tone(inst, m, dur, rel):
    r, x = min(bank(inst), key=lambda t: abs(t[0] - m)); y = resample(x, 2 ** ((m - r) / 12)); L = N(dur + rel)
    y = y[:L].copy()
    if len(y) == L: k = min(N(rel), L); y[-k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    else: k = min(N(0.15), len(y)); y[-k:] *= np.linspace(1, 0, k)
    return y


class Song:
    def __init__(s, bpm, beats, seed): s.q = 60 / bpm; s.d = beats * s.q; s.n = N(s.d); s.d = s.n / SR; s.dry = np.zeros((2, s.n)); s.wet = np.zeros((2, s.n)); s.r = R(seed)
    def add(s, x, beat, vol, pan=0.0, wet=0.3, hum=0.006):
        t = (beat * s.q + s.r.uniform(-hum, hum)) % s.d; a = (pan + 1) * np.pi / 4; v = vol * s.r.uniform(0.92, 1.05)
        for c, g in ((0, np.cos(a)), (1, np.sin(a))): addc(s.dry[c], x * g * v, t); addc(s.wet[c], x * g * v * wet, t)
    def line(s, inst, start, text, vol, pan=0.0, wet=0.3, rel=0.25, leg=1.0, oct=0):
        b = start
        for tok in text.replace('|', ' ').split():
            n, _, l = tok.partition(':'); l = float(l or 1)
            if n != 'r': s.add(tone(inst, midi(n) + 12 * oct, l * s.q * leg, rel), b, vol * (1.08 if (b - start) % 4 == 0 else 1), pan, wet)
            b += l
        return b
    def out(s, tau=0.5, amt=1.0, hi=5200):
        w = np.stack([conv(s.wet[c], ir(tau * 5, tau, R(90 + c), 220, hi, 0.018), True) for c in (0, 1)]); k = np.sqrt((s.wet ** 2).mean() / ((w ** 2).mean() + 1e-12)); x = s.dry + w * k * amt; return np.stack([shape(c, bp(38, None, 3), True) for c in x])


CH = {'': (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'm7': (0, 3, 7, 10), 'M7': (0, 4, 7, 11)}


def chord(c):
    """'Em7' → 根音的音级和和弦里的音级"""
    k = 1 + (len(c) > 1 and c[1] in '#b'); root = (SEMI[c[0]] + (0 if k == 1 else 1 if c[1] == '#' else -1)) % 12; return root, [(root + i) % 12 for i in CH[c[k:]]]


def near(pcs, lo, n):
    """从 lo 往上数，取和弦里的 n 个音"""
    o = []; m = lo
    while len(o) < n:
        if m % 12 in pcs: o.append(m)
        m += 1
    return o

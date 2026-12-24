# 乐器：钢琴、竖琴、大提琴、木琴、鼓用 CC0 实录；八音盒自己合成。
# 每个采样的真音高用数量出来，写进 目录.js，弹的时候按真音高变调，所以准。
from 音 import *
import re
OUT, LOOP, META = {}, {}, {}
A_ = 'Versilian Studios（Sam Gossner 等）'
V = {'来源': 'VCSL（Versilian Community Sample Library）实录，剪短、调响度', '作者': A_, '许可': 'CC0 1.0', '网址': 'https://github.com/sgossner/VCSL'}
C = {'来源': 'VSCO 2 Community Edition 实录，剪短、调响度', '作者': A_, '许可': 'CC0 1.0', '网址': 'https://github.com/sgossner/VSCO-2-CE'}
HOLD = {'钢琴': {'range': [21, 108], 'soft': 1, 'rel': 0.3}, '竖琴': {'range': [28, 100], 'soft': 1, 'rel': 0.6}, '大提琴': {'range': [36, 72], 'rel': 0.35, 'loop': {}}, '木琴': {'range': [60, 96], 'rel': 0.3}, '八音盒': {'range': [60, 96], 'rel': 0.8}}
SEMI = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def nominal(n): m = re.match(r'([A-G])(#?)(-?\d)', n); return 12 * (int(m[3]) + 1) + SEMI[m[1]] + bool(m[2])


def f0(x, m, lo=0.12, hi=1.2):
    """量真音高：前几个泛音各量两次（看相位转多快、看频谱峰在哪），丢掉太弱的，取按强弱的中位。返回带小数的 MIDI 音高"""
    hi = min(hi, len(x) / SR - 0.05); a = x[N(lo):N(hi)]; n = 1 << 18; S = np.abs(np.fft.rfft(a * np.hanning(len(a)), n)); f = np.arange(len(S)) * SR / n; b = 440 * 2 ** ((m - 69) / 12); E = []
    for h in range(1, 7 if m < 60 else 2):
        k = np.where((f > b * h * 0.965) & (f < b * h * 1.035))[0]; i = k[np.argmax(S[k])]; E += [(69 + 12 * np.log2(f[i] / h / 440), S[i]), (slope(x, m, lo, hi, h), S[i])]
    t = max(w for _, w in E); E = sorted((e, w) for e, w in E if w > t * 0.12); c = np.cumsum([w for _, w in E]); k = int(np.searchsorted(c, c[-1] / 2)); near = [(e, w) for e, w in E if abs(e - E[k][0]) < 0.10]; return sum(e * w for e, w in near) / sum(w for _, w in near)


def onset(x):
    a = np.abs(x); i = np.argmax(a > 0.03 * a.max()); return max(0, i - N(0.002))


def fade(x, d, out): x = x[:N(d)].copy(); k = min(N(out), len(x)); x[-k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2; j = N(0.0015); x[:j] *= np.linspace(0, 1, j); return x


def put(name, inst, x, root, src, br=56, **k): OUT[name] = x; META[name] = {'kind': 'note', 'inst': inst, 'root': root, 'lufs': -18, 'br': br, 'src': src, **k}


def octave(x, m):
    """库里标的八度不一定按中央 C = C4：在上下几个八度里找最合的那个"""
    a = x[N(0.08):N(0.8)]; S = np.abs(np.fft.rfft(a * np.hanning(len(a)), 1 << 17)); f = np.arange(len(S)) * SR / (1 << 17); best = None
    for o in (-12, 0, 12, 24):
        b = 440 * 2 ** ((m + o - 69) / 12)
        if b < 25 or b > 9000: continue
        g = lambda q: S[(f > q * 0.975) & (f < q * 1.025)].max() if q < SR * 0.47 else 0
        on = sum(g(b * h) / h ** 0.3 for h in (1, 2, 3, 4, 5)); off = sum(g(b * (h + 0.5)) for h in (0, 1, 2, 3)); s = on - 1.2 * off
        if best is None or s > best[0]: best = (s, o)
    return best[1]


def sampled():
    fs = sorted(os.listdir(os.path.join(RAW, '乐器')))
    for f in fs:
        inst, _, note = f[:-4].partition('_')
        if inst not in ('钢琴', '竖琴', '木琴', '大提琴'): continue
        if f in ('钢琴_D1.wav', '钢琴_D2.wav'): continue  # 这两根弦的最低那层偏低二十多音分，不用，拿两边的变调
        x = load(f); m = nominal(note); m += octave(x, m); x = x[onset(x):]; x = shape(x, bp(25, None, 3))
        if inst == '钢琴': d = 4.2 if m < 50 else 3.4 if m < 72 else 2.4 if m < 86 else 1.3; put(f'钢琴_{m}', inst, fade(x, d, d * 0.6), f0(x, m), V)
        if inst == '竖琴': d = 3.0 if m < 60 else 2.2 if m < 80 else 1.3; put(f'竖琴_{m}', inst, fade(x, d, d * 0.6), f0(x, m, 0.06, 0.9), V)
        if inst == '木琴': put(f'木琴_{m}', inst, fade(x, 0.7, 0.4), f0(x, m, 0.02, 0.35), V)
        if inst == '大提琴':  # 拉长音：中间一段首尾接好，按住就一直拉
            r = f0(x, m, 0.75, 2.5); a, L, X = N(0.7), N(1.5), N(0.35); b = x[a:a + L + X].copy(); w = np.linspace(0, 1, X); body = b[X:].copy(); body[-X:] = body[-X:] * np.cos(w * np.pi / 2) + b[:X] * np.sin(w * np.pi / 2)
            y = np.concatenate([x[:a + X], body, body[:N(0.2)]]); y[:N(0.03)] *= np.linspace(0, 1, N(0.03)); n = f'大提琴_{m}'; put(n, inst, y, r, C); HOLD['大提琴']['loop'][n] = [round((a + X) / SR + 0.05, 5), round(len(body) / SR, 6)]
    for f in fs:
        if f.startswith('鼓_'): x = load(f); x = shape(x[onset(x):], bp(30, None, 3)); n = f[2:-4]; d = {'吊镲': 2.6, '开镲': 1.1, '闭镲': 0.2, '大鼓': 0.8}.get(n, 0.6); q = re.sub(r'\d', '', n); OUT[n if n[-1].isdigit() else n + '1'] = fade(x, d, d * 0.7); META[n if n[-1].isdigit() else n + '1'] = {'src': V, 'br': 56, 'lufs': -16 if q != '吊镲' else -18}


def box(m, d=2.4):
    """八音盒：钢齿一拨，泛音不整齐，尾巴长"""
    f = 440 * 2 ** ((m - 69) / 12); q = 0.75 * (72 / m) ** 2.2; return fade(mix(d, (modal(d, [f, f * 2.0, f * 3.01, f * 5.42, f * 8.9], [q, q * 0.5, q * 0.35, q * 0.12, q * 0.05], [1, 0.22, 0.10, 0.12, 0.05]), 0.8), (noise(0.02, R(m), 3000, 9000) * ad(0.02, 0.0005, 0.003), 0.03)), d, d * 0.5)


def boxes():
    for m in range(62, 98, 5): put(f'八音盒_{m}', '八音盒', box(m, 2.2 if m < 80 else 1.4), float(m), {'来源': '用程序自己合成', '作者': '本项目自制', '许可': '自有，可随意使用', '网址': ''}, 40)


if not os.environ.get('只要工具'): sampled(); boxes()
if __name__ == '__main__':
    for n, v in META.items():
        if v.get('kind') == 'note': print(n, round((v['root'] - round(v['root'])) * 100, 1), '音分', round(len(OUT[n]) / SR, 2), end=' | ')

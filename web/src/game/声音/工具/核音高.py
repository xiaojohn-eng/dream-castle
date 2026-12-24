# 第三种办法，在压好的 mp3 上再量一遍：拿一把“梳子”（基音和它的 2、3…倍）去对，哪个音高对得最齐就是哪个
import json
from 音 import *
d = json.load(open(os.path.join(RAW, '成品', '乐器.json'))); W = {'钢琴': (0.08, 1.3), '竖琴': (0.05, 1.0), '木琴': (0.01, 0.35), '大提琴': (0.7, 2.6), '八音盒': (0.02, 1.0)}; T_ = {}
for n, v in d.items():
    if v.get('kind') != 'note': continue
    x = load(n + '.mp3', '成品'); i = v['inst']; m = round(v['root']); a, b = W[i]; x = x[N(a):min(N(b), len(x) - N(0.03))]; y = x * np.hanning(len(x)); S = np.abs(np.fft.rfft(y, 1 << 19)); hs = range(1, 7) if m < 60 and i not in ('木琴', '八音盒') else (1,)
    c = np.arange(-40, 40.1, 0.5); f = 440 * 2 ** ((v['root'] + c / 100 - 69) / 12); w = max(3.0, 0.004 * f.mean()); s = np.zeros(len(c))
    for h in hs:  # 每个泛音附近的能量对音高差做重心
        q = f * h * (1 << 19) / SR; g = np.interp(q, np.arange(len(S)), S) ** 2; s += g / 1.0
    k = s > s.max() * 0.25; T_.setdefault(i, []).append((float((c[k] * s[k]).sum() / s[k].sum()), n))
for i, l in T_.items(): w = max(l, key=lambda t: abs(t[0])); print(i, len(l), '个采样；最大差', round(w[0], 2), '音分', w[1], '；超 5 音分的', [(n, round(e, 1)) for e, n in l if abs(e) > 5])
json.dump({i: round(max(abs(e) for e, _ in l), 2) for i, l in T_.items()}, open(os.path.join(RAW, '音高误差.json'), 'w'), ensure_ascii=False)

# 做声音的小工具箱：只用 numpy。所有声音先在 32000 Hz 上做。
import os, subprocess
import numpy as np
SR = 32000
H = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(H, '..', '_原料')


def R(seed): return np.random.default_rng(seed)
def N(d): return int(round(d * SR))
def T(d): return np.arange(N(d)) / SR


def curve(d, pts, smooth=0.008):
    """折线 [(时刻, 值)...] → 每个样点一个值，稍微抹圆"""
    t = T(d); a = np.interp(t, [p[0] for p in pts], [p[1] for p in pts]); k = N(smooth)
    if k > 2 and len(a) > 3 * k:
        w = np.hanning(k + 2)[1:-1]; w /= w.sum(); a = np.convolve(np.pad(a, (k, k), 'edge'), w, 'same')[k:-k]
    return a


def shape(x, g, circ=False):
    """按频率整形；g(f) 给每个频率的倍数。circ=True 时首尾相接（做循环用）"""
    n = len(x); m = n if circ else -(-(n + N(0.25)) // 4096) * 4096; X = np.fft.rfft(x, m); f = np.fft.rfftfreq(m, 1 / SR)
    return np.fft.irfft(X * g(np.maximum(f, 1e-3)), m)[:n]


def bp(lo, hi, k=2, tilt=0.0):
    """带通：lo、hi 是两边，k 越大越陡，tilt 是每倍频程加减多少分贝"""
    def g(f):
        a = np.ones_like(f)
        if lo: a = a / np.sqrt(1 + (lo / f) ** (2 * k))
        if hi: a = a / np.sqrt(1 + (f / hi) ** (2 * k))
        return a * 10 ** (tilt * np.log2(f / 1000) / 20) if tilt else a
    return g


def noise(d, r, lo=None, hi=None, k=2, tilt=0.0, circ=False):
    x = shape(r.standard_normal(N(d)), bp(lo, hi, k, tilt), circ); return x / (x.std() + 1e-9)


def sweepnoise(d, r, cpts, q=1.2, circ=False):
    """中心频率会走的风声：几条带通叠起来，按中心频率加权"""
    n = N(d); c = np.log2(curve(d, cpts, 0.02)); fs = np.arange(6.5, 13.8, 0.5); out = np.zeros(n)
    for b in fs:
        w = np.exp(-0.5 * ((c - b) * q) ** 2)
        if w.max() > 0.01: out += noise(d, r, 2 ** (b - 0.35), 2 ** (b + 0.35), 3, circ=circ) * w
    return out / (out.std() + 1e-9)


def ad(d, a, tau, hold=0.0):
    """起音 a 秒，停 hold 秒，再按 tau 衰减；最后 5 毫秒收到 0"""
    t = T(d); e = np.where(t < a, 0.5 - 0.5 * np.cos(np.pi * np.minimum(t / max(a, 1e-4), 1)), np.exp(-np.maximum(t - a - hold, 0) / tau)); return tail(e)


def tail(x, d=0.006):
    x = x.copy(); k = min(N(d), len(x)); x[-k:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, k)); return x


def osc(f, d=None, ph=0.0):
    """f 是每样点的频率（或一个数）"""
    f = np.full(N(d), float(f)) if np.isscalar(f) else f
    return np.sin(2 * np.pi * np.cumsum(f) / SR + ph)


def modal(d, fs, taus, amps, r=None, det=0.0):
    t = T(d); out = np.zeros(len(t))
    for f, q, a in zip(fs, taus, amps):
        f = f * (1 + (r.uniform(-det, det) if r is not None else 0))
        if f < SR * 0.47: out += a * np.exp(-t / q) * np.sin(2 * np.pi * f * t + (r.uniform(0, 6.28) if r is not None else 0))
    k = N(0.0012); out[:k] *= np.linspace(0, 1, k); return tail(out)


def thump(d, f0, f1, tau, a=0.002):
    # 压一下，长出 3、5 倍的泛音：手机小喇叭放不出低音，靠泛音听见
    t = T(d); f = f1 + (f0 - f1) * np.exp(-t / (tau * 0.5)); x = osc(f) * ad(d, a, tau); y = np.tanh(3.2 * x + 0.5) - np.tanh(0.5); return tail(0.45 * x + 0.62 * y * ad(d, a, tau * 1.2))


def mix(d, *parts):
    """parts: (声音, 大小, 起点秒)"""
    out = np.zeros(N(d))
    for p in parts:
        x, g, t0 = (*p, 0.0)[:3]; i = N(t0); m = min(len(x), len(out) - i)
        if m > 0: out[i:i + m] += x[:m] * g
    return tail(out)


def addc(buf, x, t0):
    """循环叠加：超出尾巴的绕回开头"""
    i = (N(t0) + np.arange(len(x))) % len(buf); np.add.at(buf, i, x)


def bubble(f, tau, rise=2.0):
    """一个水泡：越来越尖的小正弦"""
    d = min(0.35, tau * 7); t = T(d); return np.sin(2 * np.pi * (f * t + 0.5 * f * rise * t * t)) * np.exp(-t / tau) * np.minimum(1, t / 0.0015)


def bubbles(d, r, rate, flo, fhi, circ=False, env=None, tau=(0.006, 0.03)):
    """一堆水泡：小的多，大的少"""
    n = N(d); out = np.zeros(n)
    for _ in range(int(rate * d)):
        t0 = r.uniform(0, d); f = np.exp(r.uniform(np.log(flo), np.log(fhi))); q = r.uniform(*tau) * (900 / f) ** 0.4; a = (flo / f) ** 0.35 * r.uniform(0.2, 1) ** 2
        if env is not None: a *= np.interp(t0, [p[0] for p in env], [p[1] for p in env])
        b = bubble(f, q, r.uniform(0.5, 5)) * a
        if circ: addc(out, b, t0)
        else:
            i = N(t0); m = min(len(b), n - i); out[i:i + m] += b[:m]
    return out / (out.std() + 1e-9)


def voice(d, f0, form, amp, r, breath=0.05, vib=(0, 6), rough=0.0, roll=1.1, jit=0.006, bw=(110, 150, 240, 320)):
    """嗓音：基频会走，口形（共振峰）会走。f0: 折线；form: [(时刻,(F1,F2,F3))...]；amp: 折线"""
    n = N(d); t = T(d); f = curve(d, f0, 0.012); f = f * (1 + vib[0] * np.sin(2 * np.pi * vib[1] * t))
    j = r.standard_normal(n // 200 + 4); f = f * (1 + jit * np.interp(np.arange(n), np.arange(len(j)) * 200, j)); ph = 2 * np.pi * np.cumsum(f) / SR
    F = [curve(d, [(p[0], p[1][i]) for p in form], 0.015) for i in range(3)]; FA = (1.0, 0.7, 0.32); out = np.zeros(n)
    def gain(x): return sum(a / np.sqrt(1 + ((x - q) / b) ** 2) for a, q, b in zip(FA, F, bw)) + 0.02
    for k in range(1, int(14000 / f.min()) + 1):
        fk = f * k; on = np.clip((14500 - fk) / 1500, 0, 1)
        if on.max() <= 0: break
        out += on * gain(fk) * k ** -roll * np.sin(ph * k + k * k * 0.3)
    if rough: out *= 1 + rough * np.sign(np.sin(ph / 2)) * 0.5 + rough * 0.4 * noise(d, r, 20, 90)
    A = curve(d, amp, 0.006); m = len(out); h = noise(d, r, 300, 9000)
    H_ = np.zeros(n)
    for a, q in zip(FA, (F[0].mean(), F[1].mean(), F[2].mean())): H_ += a * noise(d, r, q * 0.8, q * 1.25, 3)
    out = out / (np.abs(out).max() + 1e-9); return tail(out * A + breath * (0.75 * H_ + 0.25 * h) * np.maximum(A, 0) ** 0.7, 0.01)


def ir(d, tau, r, lo=200, hi=6000, pre=0.012):
    x = noise(d, r, lo, hi, 1) * np.exp(-T(d) / tau); x[:N(pre)] *= np.linspace(0, 1, N(pre)) ** 2; return x / np.sqrt((x ** 2).sum())


def conv(x, h, circ=False):
    if circ:
        L = len(x); hh = np.zeros(L); np.add.at(hh, np.arange(len(h)) % L, h); return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(hh), L)
    m = len(x) + len(h); return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(h, m), m)


def room(x, amt=0.12, tau=0.12, seed=1, more=0.15):
    """给一点点屋子的回声，不发干"""
    y = np.pad(x, (0, N(more))); w = conv(y, ir(tau * 5, tau, R(seed)))[:len(y)]; return tail(y + amt * w * (np.abs(x).max() / (np.abs(w).max() + 1e-9)) * 1.2, 0.03)


def load(name, sub='乐器', ch=1, sr=SR):
    """读实录：转单声道 32000 Hz"""
    p = name if os.path.isabs(name) else os.path.join(RAW, sub, name)
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', str(ch), '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(b, np.float32).astype(np.float64); return x if ch == 1 else x.reshape(-1, ch).T


def resample(x, ratio):
    """变调：ratio 2 = 高八度（三次插值）"""
    if ratio > 1.02: x = shape(x, bp(None, SR * 0.46 / ratio, 6))
    p = np.arange(0, len(x) - 3, ratio); i = p.astype(int); f = p - i; x = np.pad(x, (1, 3)); a, b, c, e = x[i], x[i + 1], x[i + 2], x[i + 3]
    return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - e + f * (3 * (b - c) + e - a)))


# ---------- 量 ----------
def slope(x, m, t0, t1, h=1):
    """另一种量音高的办法：只留第 h 个泛音，看相位一秒转多少圈（揉弦时得平均音高）"""
    b = 440 * 2 ** ((m - 69) / 12) * h; x = x[:N(t1 + 0.3)]; n = -(-len(x) // 65536) * 65536; X = np.fft.fft(x, n); f = np.fft.fftfreq(n, 1 / SR); g = np.where(f > 0, np.exp(-0.5 * ((f - b) / (b * 0.028 + 3)) ** 2), 0); z = np.fft.ifft(X * g * 2)[N(t0):N(t1)]
    w = np.abs(z[1:]) * np.abs(z[:-1]); d = np.angle(z[1:] * np.conj(z[:-1])); return 69 + 12 * np.log2((d * w).sum() / w.sum() * SR / 2 / np.pi / h / 440)


def _bq(f, b, a):
    z = np.exp(-2j * np.pi * f / 48000); return np.abs((b[0] + b[1] * z + b[2] * z * z) / (1 + a[0] * z + a[1] * z * z))


def kweight(x):
    """BS.1770 的听感加权（在频率上算，用 48k 的标准系数）"""
    g = lambda f: _bq(f, (1.53512485958697, -2.69169618940638, 1.19839281085285), (-1.69065929318241, 0.73248077421585)) * _bq(f, (1, -2, 1), (-1.99004745483398, 0.99007225036621))
    return shape(x, g)


def loud(x):
    """最响一段（不超过 0.4 秒）的响度 LUFS；比 0.4 秒短的按自己有声的那段算"""
    x = np.atleast_2d(x); e = sum(kweight(c) ** 2 for c in x); w = N(0.4); n = len(e)
    if n < w:
        c = np.cumsum(e); w = max(N(0.03), int(np.searchsorted(c, c[-1] * 0.97) - np.searchsorted(c, c[-1] * 0.01)))
    c = np.concatenate([[0], np.cumsum(e)]); return -0.691 + 10 * np.log10(max((c[w:] - c[:-w]).max() / w, 1e-12))


def lufs(x):
    """整段响度（带门限，标准做法）"""
    x = np.atleast_2d(x); e = sum(kweight(c) ** 2 for c in x); w, h = N(0.4), N(0.1)
    if len(e) < w: return loud(x)
    c = np.concatenate([[0], np.cumsum(e)]); b = np.array([(c[i + w] - c[i]) / w for i in range(0, len(e) - w + 1, h)]); l = -0.691 + 10 * np.log10(b + 1e-12); k = l > -70
    if not k.any(): return -99.0
    th = -0.691 + 10 * np.log10(b[k].mean()) - 10; return float(-0.691 + 10 * np.log10(b[k & (l > th)].mean()))


def tpeak(x):
    """真峰值：补 4 倍样点再找最大"""
    x = np.atleast_2d(x); o = 0
    for c in x:
        n = len(c); X = np.fft.rfft(c); o = max(o, np.abs(np.fft.irfft(X, n * 4) * 4).max())
    return 20 * np.log10(o + 1e-12)


def limit(x, ceil=0.8):
    """软压顶：超过的地方提前 2 毫秒慢慢压下来"""
    x2 = np.atleast_2d(x); a = np.abs(x2).max(0); g = np.minimum(1, ceil / np.maximum(a, 1e-9)); k = N(0.004); n = len(g)
    p = np.pad(g, k, 'edge'); m = np.lib.stride_tricks.sliding_window_view(p, 2 * k + 1).min(1); w = np.hanning(2 * k + 1); w /= w.sum(); s = np.convolve(np.pad(m, k, 'edge'), w, 'valid')[:n]
    y = x2 * np.minimum(s, 1); return y if x.ndim > 1 else y[0]


def level(x, target, ceil=0.8, kind='sfx'):
    f = lufs if kind != 'sfx' else loud
    for _ in range(4): x = limit(x * 10 ** ((target - f(x)) / 20), ceil)
    return x

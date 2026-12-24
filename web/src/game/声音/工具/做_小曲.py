# 屋里放的两首短曲（唱片机、舞台），自己写、自己编。有远近，所以是单声道
from 谱 import *
OUT, LOOP, META = {}, {}, {}
SRC = {'来源': '曲子自己写、自己编；乐器音色用 VCSL 和 VSCO 2 CE 的 CC0 采样，八音盒自己合成', '作者': '本项目自制（采样：Versilian Studios）', '许可': '曲子自有；采样 CC0 1.0', '网址': 'https://github.com/sgossner/VCSL'}


def record():  # 降 B 大调慢狐步，每分钟 104 拍，8 小节：老唱片味道
    s = Song(104, 32, 11); H = 'Bb Gm Cm F7 Bb Gm Cm/F7 Bb'.split()
    M = 'D5:1.5 C5:.5 Bb4:1 D5:1 | F5:1.5 D5:.5 G4:2 | Eb5:1 D5:.5 C5:.5 G5:1 Eb5:1 | C5:2 A4:1 r:1 | D5:.5 F5:.5 Bb5:1.5 A5:.5 F5:1 | G5:1.5 F5:.5 D5:2 | Eb5:1 G5:.5 Eb5:.5 C5:1 A4:1 | Bb4:2.5 r:1.5'
    s.line('大提琴', 0, M, 0.42, 0, 0.3, 0.15, 1.0); s.line('钢琴', 0, M, 0.3, 0, 0.3, 0.2, 1.1)
    for i, h in enumerate(H):
        ps = h.split('/')
        for j, c in enumerate(ps):
            root, pcs = chord(c); w = 4 // len(ps); t = i * 4 + j * w
            for k in range(w):
                if k % 2 == 0: s.add(tone('拨弦', near([root if k == 0 else pcs[2]], 40, 1)[0], 0.4, 0.2), t + k, 0.5)
                else:
                    for n in near(pcs, 57, 3): s.add(tone('钢琴', n, 0.2, 0.12), t + k, 0.18)
    x = s.out(0.3, 0.6).mean(0); x = shape(x, bp(170, 4200, 2), True); r = R(12); x = x / x.std() * 0.1 + noise(len(x) / SR, r, 900, 6000, 1, circ=True)[:len(x)] * 0.003
    for _ in range(40): addc(x, noise(0.006, r, 1500, 7000) * ad(0.006, 0.0004, 0.001) * r.uniform(0.02, 0.08), r.uniform(0, len(x) / SR))
    return x


def dance():  # A 小调到 C，每分钟 120 拍，8 小节：拍手跺脚的小舞曲
    s = Song(120, 32, 13); H = 'Am F C G Am F G C'.split()
    M = 'E5:.5 A5:.5 r:.5 A5:.5 B5:.5 C6:.5 A5:1 | A5:.5 C6:.5 r:.5 C6:.5 A5:.5 F5:.5 A5:1 | G5:.5 C6:.5 r:.5 C6:.5 D6:.5 E6:.5 C6:1 | D6:.5 B5:.5 G5:.5 B5:.5 D6:1 r:1 | E6:.5 E6:.5 r:.5 C6:.5 A5:.5 C6:.5 E6:1 | F6:.5 E6:.5 C6:.5 A5:.5 C6:1 A5:1 | B5:.5 D6:.5 G5:.5 B5:.5 D6:.5 E6:.5 D6:.5 B5:.5 | C6:1 G5:.5 E5:.5 C5:1 r:1'
    s.line('木琴', 0, M, 0.55, 0, 0.2, 0.2, 1.4); s.line('钢琴', 0, M, 0.25, 0, 0.2, 0.2, 0.9)
    r = R(14); kick = mix(0.2, (thump(0.18, 190, 62, 0.05, 0.001), 1)); kick *= 10 ** ((-16 - loud(kick)) / 20); clap = mix(0.12, *[(noise(0.1, r, 900, 2800, 2) * ad(0.1, 0.0008, 0.012), 0.25, k) for k in (0, 0.009, 0.019)]); clap *= 10 ** ((-20 - loud(clap)) / 20)
    for i, c in enumerate(H):
        root, pcs = chord(c); b = near([root], 40, 1)[0]
        for k in range(8): s.add(tone('拨弦', b + (12 if k % 2 else 0), 0.2, 0.1), i * 4 + k * 0.5, 0.5 if k % 2 == 0 else 0.36, 0, 0.1)
        for k in range(4):
            s.add(kick, i * 4 + k, 0.8, 0, 0.05, 0.002)
            if k % 2: s.add(clap, i * 4 + k, 0.6, 0, 0.2, 0.003)
            for n in near(pcs, 60, 3): s.add(tone('钢琴', n, 0.12, 0.08), i * 4 + k + 0.5, 0.16, 0, 0.15)
    return s.out(0.25, 0.5).mean(0)


for n, f in (('唱片机曲', record), ('舞曲', dance)): LOOP[n] = f(); META[n] = {'lufs': -18, 'br': 56, 'src': SRC, 'vol': 0.5, 'far': 16, 'kind': 'music'}

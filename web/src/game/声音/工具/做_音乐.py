# 四首背景音乐：自己写的旋律、自己配的和弦，用 CC0 采样和自己合成的八音盒弹
import sys
from 谱 import *
from 音 import *
OUT, LOOP, META = {}, {}, {}
SRC = {'来源': '曲子自己写、自己编；乐器音色用 VCSL 和 VSCO 2 CE 的 CC0 采样，八音盒自己合成', '作者': '本项目自制（采样：Versilian Studios）', '许可': '曲子自有；采样 CC0 1.0', '网址': 'https://github.com/sgossner/VCSL'}


def garden():  # G 大调，每分钟 92 拍，24 小节：长笛唱，竖琴流水，低音拨弦
    s = Song(92, 96, 1); H = 'G Em7 C D G Bm C/D G C G Am D Em C Am7 D G Em C D Bm Em Am/D G'.split()
    A = 'B4:1 D5:1 E5:.5 D5:.5 B4:1 | G4:1.5 A4:.5 B4:2 | C5:.5 D5:.5 E5:1 G5:1 E5:1 | D5:2.5 r:1.5 | B4:1 D5:1 G5:1 F#5:.5 E5:.5 | F#5:1.5 D5:.5 B4:2 | E5:1 D5:.5 C5:.5 A4:1 C5:1 | B4:3 r:1'
    B = 'E5:1.5 F#5:.5 G5:1 E5:1 | D5:2 B4:1 D5:1 | C5:1.5 D5:.5 E5:1 C5:1 | A4:3 r:1 | G4:1 B4:1 E5:1 G5:1 | A5:1.5 G5:.5 E5:2 | G5:1 E5:.5 D5:.5 C5:1 E5:1 | F#5:1 E5:1 D5:2'
    C = 'B4:1 D5:1 E5:.5 D5:.5 B4:1 | E5:1 D5:.5 B4:.5 G4:2 | C5:.5 D5:.5 E5:1 G5:1 E5:1 | A5:1.5 F#5:.5 D5:2 | D5:1 F#5:1 B5:1 A5:.5 F#5:.5 | G5:2 E5:1 B4:1 | C5:1 E5:1 D5:1 F#5:1 | G5:2.5 r:1.5'
    s.line('长笛', 0, A, 0.62, 0.12, 0.45, 0.18); s.line('竖琴', 32, B, 0.6, -0.1, 0.4, 0.9, 1.5); s.line('木琴', 32, B, 0.12, 0.35, 0.5, 0.2); s.line('长笛', 64, C, 0.62, 0.12, 0.45, 0.18)
    for i, h in enumerate(H):
        parts = h.split('/')
        for j, c in enumerate(parts):
            root, pcs = chord(c); w = 4 / len(parts); t0 = i * 4 + j * w; ns = near(pcs, 55, 5); pat = [0, 2, 1, 3, 2, 4, 3, 1][:int(w * 2)]
            for k, p in enumerate(pat): s.add(tone('竖琴', ns[p], 0.9, 0.8), t0 + k * 0.5, 0.26 if k else 0.33, -0.35 + 0.08 * p, 0.4)
            b = near([root], 38, 1)[0]; s.add(tone('拨弦', b, 0.8, 0.4), t0, 0.5, 0.05, 0.2)
            if w == 4: s.add(tone('拨弦', near([pcs[2]], 38, 1)[0], 0.7, 0.4), t0 + 2, 0.36, 0.05, 0.2)
            if i >= 16: s.add(tone('大提琴', near([pcs[1]], 50, 1)[0], w * s.q * 0.95, 0.35), t0, 0.16, 0.3, 0.5)
    return s.out(0.45, 0.75)


def castle():  # D 大调圆舞曲，每分钟 96 拍，32 小节：钢琴、大提琴、竖琴
    s = Song(96, 96, 2); H = 'D D G A Bm F#m G A D D G Em D A7 D D Bm F#m G D Em Bm E7 A D D G A Bm Em A7 D'.split()
    A = 'F#5:2 A5:1 | D5:2 E5:1 | G5:1.5 F#5:.5 E5:1 | C#5:3 | D5:1 F#5:1 B5:1 | A5:2 F#5:1 | G5:1 F#5:.5 E5:.5 D5:1 | E5:3 | F#5:2 A5:1 | D6:2 A5:1 | B5:1 A5:.5 G5:.5 B5:1 | G5:2 E5:1 | F#5:1.5 G5:.5 A5:1 | G5:1 E5:1 C#5:1 | D5:3 | r:3'
    B = 'B3:2 D4:1 | C#4:2 A3:1 | B3:1 D4:1 G4:1 | F#4:3 | G4:1.5 F#4:.5 E4:1 | D4:2 F#4:1 | E4:1 D4:1 B3:1 | C#4:3'
    C = 'F#5:2 A5:1 | D5:1 E5:1 F#5:1 | B5:2 G5:1 | A5:2 E5:1 | F#5:1 D5:1 B4:1 | E5:1 G5:1 B5:1 | A5:1 G5:.5 E5:.5 C#5:1 | D5:3'
    s.line('钢琴', 0, A, 0.62, 0.1, 0.4, 0.5, 1.15); s.line('大提琴', 48, B, 0.55, -0.12, 0.45, 0.18, 1.0); s.line('钢琴', 72, C, 0.62, 0.1, 0.4, 0.5, 1.15); s.line('长笛', 72, C, 0.2, 0.3, 0.6, 0.2)
    for i, h in enumerate(H):
        root, pcs = chord(h); b = near([root], 38, 1)[0]; ns = near(pcs, 57, 3); t = i * 3; s.add(tone('钢琴', b, 1.6, 0.5), t, 0.34, -0.15, 0.3)
        for k in (1, 2):
            for n in ns: s.add(tone('钢琴' if i < 16 or i >= 24 else '竖琴', n, 0.42, 0.3), t + k, 0.15 if i < 16 or i >= 24 else 0.24, -0.2, 0.35)
        if i % 2 == 0 and not 16 <= i < 24: s.add(tone('大提琴', near([pcs[2]], 45, 1)[0], 3 * s.q * 0.95, 0.4), t, 0.15, -0.35, 0.5); s.add(tone('大提琴', near([pcs[1]], 50, 1)[0], 3 * s.q * 0.95, 0.4), t, 0.12, -0.3, 0.5)
        if i in (7, 15, 23, 31):
            for k, n in enumerate(near(pcs, 69, 6)): s.add(tone('竖琴', n, 1, 0.8), t + 1 + k / 3, 0.2, 0.4, 0.5)
    return s.out(0.7, 0.9)


def game():  # C 大调，每分钟 152 拍，32 小节：木琴蹦跳，拨弦低音，小鼓
    s = Song(152, 128, 3); H = 'C Am F G C Am Dm G C Am F G C Am Dm/G C F G Em Am F G C G C Am F G C Am Dm/G C'.split()
    A1 = 'G5:.5 E5:.5 C5:.5 E5:.5 G5:1 C6:1 | A5:.5 C6:.5 A5:.5 E5:.5 A5:1 r:1 | F5:.5 A5:.5 C6:.5 A5:.5 F5:.5 G5:.5 A5:1 | B5:.5 A5:.5 G5:.5 D5:.5 G5:1 r:1 | E5:.5 G5:.5 C6:.5 G5:.5 E6:1 D6:.5 C6:.5 | A5:1 C6:.5 A5:.5 E5:1 r:1 '
    e1 = '| D5:.5 F5:.5 A5:.5 D6:.5 C6:.5 A5:.5 F5:1 | G5:.5 A5:.5 B5:.5 D6:.5 G5:1 r:1'; e2 = '| D6:.5 C6:.5 B5:.5 A5:.5 G5:.5 F5:.5 E5:.5 D5:.5 | C5:1 C6:1 r:2'
    B = 'A5:1 C6:.5 A5:.5 F5:1 A5:1 | B5:1 D6:.5 B5:.5 G5:1 B5:1 | G5:.5 B5:.5 E6:1 B5:.5 G5:.5 E5:1 | C6:1.5 B5:.5 A5:1 r:1 | F5:.5 F5:.5 A5:.5 C6:.5 F6:1 C6:1 | G5:.5 G5:.5 B5:.5 D6:.5 G6:1 D6:1 | E6:.5 D6:.5 C6:.5 G5:.5 E5:.5 G5:.5 C6:1 | D6:1 B5:1 G5:2'
    s.line('木琴', 0, A1 + e1, 0.6, 0.15, 0.22, 0.2, 1.4); s.line('木琴', 32, A1 + e2, 0.6, 0.15, 0.22, 0.2, 1.4); s.line('长笛', 32, A1 + e2, 0.26, -0.25, 0.35, 0.08, 0.7); s.line('长笛', 64, B, 0.5, -0.1, 0.35, 0.1, 0.85); s.line('木琴', 64, B, 0.3, 0.3, 0.25, 0.2, 1.2); s.line('木琴', 96, A1 + e2, 0.6, 0.15, 0.22, 0.2, 1.4); s.line('钢琴', 96, A1 + e2, 0.3, -0.3, 0.25, 0.2, 0.9)
    dr = {k: (lambda x: x * 10 ** ((-18 - loud(x)) / 20))(load(k + '1.mp3' if k != '军鼓2' else '军鼓2.mp3', '成品')) for k in ('闭镲', '开镲', '高桶', '低桶', '军鼓')}; kick = mix(0.2, (thump(0.18, 190, 62, 0.05, 0.001), 1), (noise(0.02, R(5), 1500, 5000) * ad(0.02, 0.0005, 0.003), 0.08)); kick *= 10 ** ((-16 - loud(kick)) / 20)
    r = R(6); clap = mix(0.12, *[(noise(0.1, r, 900, 2800, 2) * ad(0.1, 0.0008, 0.012), 0.25, k) for k in (0, 0.009, 0.019)]); clap *= 10 ** ((-20 - loud(clap)) / 20)
    for i, h in enumerate(H):
        ps = h.split('/')
        for j, c in enumerate(ps):
            root, pcs = chord(c); w = 4 // len(ps); t = i * 4 + j * w; b = near([root], 40, 1)[0]; f = near([pcs[2]], 40, 1)[0]
            for k in range(w): s.add(tone('拨弦', [b, f, b + 12, f][k], 0.3, 0.15), t + k, 0.6 if k % 2 == 0 else 0.45, 0, 0.12)
            for k in range(w):
                for n in near(pcs, 60, 3): s.add(tone('钢琴', n, 0.12, 0.08), t + k + 0.5, 0.15, -0.35, 0.2)
        t = i * 4
        for k in (0, 2) + ((2.5,) if i % 2 else ()): s.add(kick, t + k, 0.75, 0, 0.05, 0.003)
        fill = i % 8 == 7
        for k in (1,) if fill else (1, 3): s.add(dr['军鼓'], t + k, 0.36, 0.05, 0.2, 0.003)
        for k in range(8): s.add(dr['闭镲'], t + k * 0.5, 0.20 if k % 2 == 0 else 0.12, 0.35, 0.1, 0.003)
        if fill:
            for k, n in enumerate(('高桶', '高桶', '低桶', '低桶')): s.add(dr[n], t + 2 + k * 0.5, 0.42, 0.2 - 0.15 * k, 0.2, 0.003)
        if 16 <= i < 24: s.add(clap, t + 1, 0.5, -0.2, 0.25); s.add(clap, t + 3, 0.5, -0.2, 0.25)
        if i % 8 == 0: s.add(dr['开镲'], t, 0.25, 0.3, 0.2)
    return s.out(0.25, 0.6)


def night():  # C 大调，每分钟 66 拍，16 小节：八音盒，慢竖琴，大提琴垫着
    s = Song(66, 64, 4); H = 'C G Am Em F C Dm7 G C Em Am FM7 C Am Dm/G C'.split(); bass = 'C3 B2 A2 E2 F2 E2 D2 G2 C3 B2 A2 F2 G2 A2 D2/G2 C2'.split()
    M = 'E5:2 G5:2 | D5:3 r:1 | C5:1 E5:1 A5:2 | G5:3 r:1 | F5:1.5 G5:.5 A5:1 C6:1 | G5:2 E5:2 | F5:1 E5:1 D5:1 A4:1 | D5:3 r:1 | E5:2 G5:1 C6:1 | B5:2 G5:2 | A5:1 B5:1 C6:1 E5:1 | A5:3 r:1 | G5:1 E5:1 C5:2 | E5:1 D5:1 C5:1 A4:1 | D5:1 F5:1 E5:1 D5:1 | C5:3 r:1'
    s.line('八音盒', 0, M, 0.55, 0.1, 0.5, 1.2, 1.6, 1)
    for i, h in enumerate(H):
        ps, bs = h.split('/'), bass[i].split('/')
        for j, c in enumerate(ps):
            root, pcs = chord(c); w = 4 / len(ps); t = i * 4 + j * w; ns = near(pcs, 52, 5); s.add(tone('大提琴', midi(bs[j]) + (12 if midi(bs[j]) < 40 else 0), w * s.q, 0.6), t, 0.2, -0.2, 0.5); s.add(tone('大提琴', near([pcs[1]], 55, 1)[0], w * s.q, 0.6), t, 0.12, 0.3, 0.6)
            for k in range(int(w)): s.add(tone('竖琴', ns[[0, 2, 4, 3][k]], 1.6, 1.0), t + k, 0.32, -0.3 + 0.15 * k, 0.5)
            for k in range(int(w)): s.add(tone('竖琴', ns[[1, 3, 2, 1][k]], 1.2, 1.0), t + k + 0.5, 0.16, 0.2, 0.5)
    return s.out(0.9, 1.0, 4200)


for n, f in (('花园白天', garden), ('城堡里', castle), ('小游戏', game), ('夜晚', night)):
    if os.environ.get('只做') and os.environ['只做'] != n: continue
    LOOP[n] = f(); META[n] = {'lufs': -24, 'br': 80, 'kind': 'music', 'src': SRC, 'vol': 1}

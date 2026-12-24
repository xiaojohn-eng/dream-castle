# 下 CC0 乐器采样（VCSL、VSCO 2 CE，都是 CC0），放 _原料/乐器/
import os, urllib.request, urllib.parse, concurrent.futures as cf
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, '..', '_原料', '乐器'); os.makedirs(D, exist_ok=True)
V, C = 'sgossner/VCSL', 'sgossner/VSCO-2-CE'
L = []
P = 'Chordophones/Zithers/Grand Piano, Steinway B/Sus/JHPiano_Sus_Close_%s_vl3_rr1.wav'
for n in 'A#0 D1 F#1 A#1 D2 F#2 A#2 D3 F#3 A#3 D4 F#4 A#4 D5 F#5 A#5 D6 F#6 A#6 D7 G#7'.split(): L.append((V, P % n, f'钢琴_{n}'))
for n in 'E1_f1 B1_mf1 F2_mf1 C3_mf3 G3_mf1 D4_mf1 A4_mf1 E5_mf1 B5_mf1 F6_mf1 D7_f1'.split(): L.append((V, f'Chordophones/Composite Chordophones/Concert Harp/KSHarp_{n}.wav', '竖琴_' + n.split('_')[0]))
for n in 'C4 G4 C5 G5 C6 G6 C7'.split(): L.append((V, f'Idiophones/Struck Idiophones/Xylophone/Medium Mallets/Xylo_Medium_{n}_ff_01_far.wav', f'木琴_{n}'))
for n in 'C1 G1 D2 A2 E3 B3 F4'.split(): L.append((C, f'Strings/Cello Section/susvib/susvib_{n}_v1_1.wav', f'大提琴_{n}'))
for n in 'C1 F2 C3 G3 D4'.split(): L.append((C, f'Strings/Cello Section/pizzT/pizzT_{n}_v1_RR1.wav', f'拨弦_{n}'))
for n in 'E3 A3 C4 E4 A4 C5 E5'.split(): L.append((C, f'Woodwinds/Flute/susvib/LDFlute_susvib_{n}_v1_1.wav', f'长笛_{n}'))
M = 'Membranophones/Struck Membranophones/'; I = 'Idiophones/Struck Idiophones/'
for p, n in [(M + 'Snare Drum, Modern 1/Snare2_HitSN_v6_rr1_Mid', '军鼓1'), (M + 'Snare Drum, Modern 1/Snare2_HitSN_v5_rr2_Mid', '军鼓2'), (M + 'Tom 1/Stick/TomH_HitS_v3_rr1_Mid', '高桶'), (M + 'Tom 2/Stick/TomL_HitS_v3_rr1_Mid', '低桶'), (M + 'Bass Drum 2/bassdrum_hit_mf1', '大鼓'), (I + 'Hi-Hat Cymbal/HiHat_HitC_v3_rr1_Mid', '闭镲'), (I + 'Hi-Hat Cymbal/HiHat_HitO_rr1_Mid', '开镲'), (I + 'Suspended Cymbal 1/susCymb1_hit_stick_f1', '吊镲')]: L.append((V, p + '.wav', '鼓_' + n))
def get(a):
    r, p, n = a; f = os.path.join(D, n + '.wav')
    if os.path.exists(f): return n, '有了'
    for k in range(3):
        try:
            b = urllib.request.urlopen(f'https://raw.githubusercontent.com/{r}/master/' + urllib.parse.quote(p), timeout=90).read(); open(f + '.part', 'wb').write(b); os.rename(f + '.part', f); return n, len(b)
        except Exception as e: err = str(e)
    return n, '没下到 ' + err
if __name__ == '__main__':
    with cf.ThreadPoolExecutor(6) as ex:
        bad = [x for x in ex.map(get, L) if str(x[1]).startswith('没')]
    print('共', len(L), '没下到', bad); raise SystemExit(1 if bad else 0)

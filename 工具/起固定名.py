#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""起固定名：把一块模型里互动表要用的件，改成电脑、手机两档一样的固定名。
只改名字那几个字，别的一个字节都不动（面、料、位置、份数、贴图原样照抄）。不看自动编号。

  python3 起固定名.py <块> <电脑|手机> <输入.glb> <输出.glb>      （档也可以写 d / m）
  python3 起固定名.py 全部 <输入夹> <输出夹>                      每块两档一口气跑完；哪块重出了，再敲一遍就行
      --块 A,B        「全部」时只跑这几块
      --只查          只对一遍，不写文件（输出可以不给）
      --认挪          份数对、网格名对，只是挪了地方：照样起名，并说清挪了多远
      --名单 x.json   另写一张：每个固定名落在哪个节点，节点里每一份是规则里的第几份
      --规则 x.json   换一张规则表（不写就用 00-设计/固定件名.json）

怎么认：先比网格名（去掉 _手机、_网页、_减、.001 这些尾巴，和前头的 box_），再比每一份的位置，差 5 厘米以内才算。
一样东西拆成几个节点：叫 名、名~2、名~3，规则里排在前面的那份在谁里面，谁就在前。
规则表里没有要改名的块（像 RAIN、SHELL_A）：原样抄一份，退出码也是 0，所以每块都能放心跑。
退出码：0 好了；1 有件对不上（下面逐件说）；2 命令敲错；3 文件读不了。只要不是 0，就没写输出文件。
只用 Python 自带的东西，Mac 和算图的电脑都能跑；一边读一边抄，内存小。
"""
import argparse, difflib, hashlib, json, math, os, re, struct, sys
from json.decoder import scanstring

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, '..', '00-设计', '固定件名.json')
NEAR = 0.05  # 米
TIER = {'电脑': '电脑', '手机': '手机', 'd': '电脑', 'm': '手机', '桌面': '电脑', '网页': '电脑'}
TAIL = re.compile(r'(\.\d{3,}|_手机版?|_mobile|_mob|_网页版?|_web|_网页再减\d*|_网页远|_预减|_减面\d*|_减\d*|_低面|_简\d*|_硬\d*|_电脑|_桌面|_desktop|_desk|_远看|_lod\d+)$', re.I)
WS = re.compile(r'[ \t\r\n]*')
FMT = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}
NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


class Bad(Exception):
    """文件读不了"""


def stem(s):
    """网格干名：去掉前头的 box_ 和一串尾巴"""
    s = s.strip()
    while s.startswith('box_'): s = s[4:]
    while True:
        t = TAIL.sub('', s)
        if t == s or not t: return s
        s = t


# ------------------------------------------------------------------ 读
def walk(t):
    """把 JSON 走一遍：各段照常解析；每个节点的名字另记下它在原文里从哪到哪。"""
    dec = json.JSONDecoder(); ws = lambda i: WS.match(t, i).end()

    def obj(i, hook):  # t[i] 是 {
        i = ws(i + 1)
        while t[i] != '}':
            k, i = scanstring(t, i + 1); i = ws(i)
            if t[i] != ':': raise Bad('JSON 坏了，第 %d 个字' % i)
            i = ws(hook(k, ws(i + 1)))
            if t[i] == ',': i = ws(i + 1)
        return i + 1

    top, nodes, span = {}, [], []

    def on_top(k, i):
        if k != 'nodes': v, j = dec.raw_decode(t, i); top[k] = v if k in ('meshes', 'accessors', 'bufferViews', 'buffers') else None; return j
        i = ws(i + 1)
        while t[i] != ']':
            n, at = {}, [i + 1, None]

            def on_node(k, i):
                if k == 'name' and t[i] == '"': n[k], j = scanstring(t, i + 1); at[:] = [i, j]
                else: n[k], j = dec.raw_decode(t, i)
                return j
            i = ws(obj(i, on_node)); nodes.append(n); span.append(tuple(at))
            if t[i] == ',': i = ws(i + 1)
        return i + 1
    obj(ws(0), on_top); top['nodes'] = nodes; return top, span


class Glb:
    def __init__(s, path):
        s.path = path; s.f = open(path, 'rb'); h = s.f.read(20)
        if len(h) < 20 or h[:4] != b'glTF' or h[16:20] != b'JSON': raise Bad('不是 glb 文件：' + path)
        s.ver, s.total, s.jl = struct.unpack('<III', h[4:16]); s.raw = s.f.read(s.jl); s.rest = 20 + s.jl  # 剩下的原样抄
        try: s.text = s.raw.decode('utf-8')
        except UnicodeDecodeError: raise Bad('JSON 段不是 utf-8：' + path)
        try: s.J, s.span = walk(s.text)
        except (ValueError, IndexError) as e: raise Bad('JSON 段坏了：%s（%s）' % (path, e))
        s.N = s.J['nodes']; s.M = s.J.get('meshes') or []; s.par = {c: i for i, n in enumerate(s.N) for c in n.get('children', ())}; s._W = {}

    def name(s, i): return s.N[i].get('name', '')
    def mesh(s, i): m = s.N[i].get('mesh'); return '' if m is None else s.M[m].get('name', '')

    def world(s, i):
        if i in s._W: return s._W[i]
        n = s.N[i]; m = n.get('matrix')
        if not m:
            (x, y, z, w), (a, b, c) = n.get('rotation', (0, 0, 0, 1)), n.get('scale', (1, 1, 1)); p = n.get('translation', (0, 0, 0))
            m = [(1 - 2 * (y * y + z * z)) * a, 2 * (x * y + w * z) * a, 2 * (x * z - w * y) * a, 0, 2 * (x * y - w * z) * b, (1 - 2 * (x * x + z * z)) * b, 2 * (y * z + w * x) * b, 0, 2 * (x * z + w * y) * c, 2 * (y * z - w * x) * c, (1 - 2 * (x * x + y * y)) * c, 0, p[0], p[1], p[2], 1]
        if i in s.par:
            A = s.world(s.par[i]); m = [sum(A[k * 4 + r] * m[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]
        s._W[i] = m; return m

    def vec3(s, ai):
        a = s.J['accessors'][ai]; bv = s.J['bufferViews'][a['bufferView']]
        if bv.get('extensions') or s.J['buffers'][bv.get('buffer', 0)].get('uri'): raise Bad('这份是压缩过的，或数据在外头。请对没压缩的 blender/out 那份跑：' + s.path)
        fmt = '<3' + FMT[a['componentType']]; sz = struct.calcsize(fmt); st = bv.get('byteStride') or sz; s.f.seek(s.rest + 8 + bv.get('byteOffset', 0) + a.get('byteOffset', 0)); raw = s.f.read(st * (a['count'] - 1) + sz)
        k = NORM.get(a['componentType'], 1) if a.get('normalized') else 1
        return [[v / k for v in struct.unpack_from(fmt, raw, st * j)] for j in range(a['count'])]

    def places(s, i):
        """这个节点每一份在哪（网页世界坐标，米）"""
        W = s.world(i); g = (s.N[i].get('extensions') or {}).get('EXT_mesh_gpu_instancing')
        if not g: return [list(W[12:15])]
        at = g['attributes']
        if 'TRANSLATION' not in at: return [list(W[12:15])] * s.J['accessors'][next(iter(at.values()))]['count']
        return [[W[r] * x + W[4 + r] * y + W[8 + r] * z + W[12 + r] for r in range(3)] for x, y, z in s.vec3(at['TRANSLATION'])]


# ------------------------------------------------------------------ 认
def pair(P, Q):
    """P 里每一份，对上 Q 里最近的一份（5 厘米内，一份只用一次）。对不上写 None"""
    H = {}; cell = lambda p: tuple(int(math.floor(v / NEAR)) for v in p)
    for j, q in enumerate(Q): H.setdefault(cell(q), []).append(j)
    L = []
    for i, p in enumerate(P):
        c = cell(p)
        for d in ((a, b, e) for a in (-1, 0, 1) for b in (-1, 0, 1) for e in (-1, 0, 1)):
            for j in H.get(tuple(u + v for u, v in zip(c, d)), ()):
                r = math.dist(p, Q[j])
                if r <= NEAR: L.append((r, i, j))
    got, used = [None] * len(P), set()
    for r, i, j in sorted(L):
        if got[i] is None and j not in used: got[i] = j; used.add(j)
    return got


def xyz(p): return '(%.2f, %.2f, %.2f)' % tuple(p)


def try_one(g, byname, way, tier, loose, taken):
    """照一种认法去找（taken：已经归了别的固定名的节点，不看）。回：(节点 -> 每份是规则里第几份, 毛病, 差多少, 对上了几份)"""
    Q = way['位置']; need = way.get('份', len(Q)); need = need.get(tier, len(Q)) if isinstance(need, dict) else need
    cand = sorted({i for m in way['网格'] for i in byname.get(stem(m), ())} - taken)
    if not cand: return {}, ('同名的网格（%s）都归了别的固定名，这一样不见了' if any(stem(m) in byname for m in way['网格']) else '没有这种网格（%s）') % '、'.join(way['网格']), 9e9, 0
    PP = {i: g.places(i) for i in cand}; allp = [(i, k, p) for i in cand for k, p in enumerate(PP[i])]; got = pair([p for _, _, p in allp], Q); hit = {}
    for (i, k, p), j in zip(allp, got): hit.setdefault(i, [None] * len(PP[i]))[k] = j
    # 同一处站着两件：规则里一份只能对一件，多出来的那件也在 5 厘米内，说不清是哪件
    twin = [(i, p, q) for (i, k, p), j in zip(allp, got) if j is None for q in [min(range(len(Q)), key=lambda q: math.dist(p, Q[q]))] if math.dist(p, Q[q]) <= NEAR]
    hit = {i: q for i, q in hit.items() if any(j is not None for j in q)}; mixed = [i for i, q in hit.items() if None in q]
    have = sum(j is not None for q in hit.values() for j in q); why = []; was = need
    if not have and not need: return {}, '这一处没有这样东西', 1, 0  # 这一档本来就没有，别处倒有同名的网格
    if have > need: need = len(Q)  # 这一档原来没有（或不齐），现在有人补上了：补齐就照收，只补一半要停
    if twin: i, p, q = twin[0]; o = next(g.name(n) for n, v in hit.items() if q in v); return hit, '对上了两件：%s 这一处，节点「%s」和「%s」都对得上，说不清要哪件' % (xyz(p), o, g.name(i)), len(twin), have
    if not mixed and have == need: return hit, '+这一档原来有 %d 份，现在补齐成 %d 份，照收' % (was, have) if have > was else '', 0, have
    if loose and len(allp) == need == len(Q):  # 认挪：份数对得上，就按最近的一一配
        left = set(range(len(Q))) - {j for q in hit.values() for j in q}; rows = [r for r, j in zip(allp, got) if j is None]; worst = 0
        for i in cand: hit.setdefault(i, [None] * len(PP[i]))
        for r, a, j in sorted((math.dist(p, Q[j]), a, j) for a, (i, k, p) in enumerate(rows) for j in left):
            i, k, p = rows[a]
            if hit[i][k] is None and j in left: hit[i][k] = j; left.discard(j); worst = max(worst, r)
        return hit, '~挪了 %d 份，最远 %.2f 米' % (len(rows), worst), 0, have
    for i in mixed: bad = [p for p, j in zip(PP[i], hit[i]) if j is None]; why.append('节点「%s」里 %d 份只有 %d 份对得上，多的在 %s' % (g.name(i), len(PP[i]), len(PP[i]) - len(bad), '、'.join(map(xyz, bad[:3]))))
    if have != need:
        used = {j for v in hit.values() for j in v}; miss = [q for j, q in enumerate(Q) if j not in used]; near = lambda q: min(math.dist(q, p) for _, _, p in allp)
        why.append('该有 %d 份，对上 %d 份' % (need, have) + (('；没对上的有 ' + '、'.join('%s（最近的同名网格离 %.2f 米）' % (xyz(q), near(q)) for q in miss[:3])) if miss and need == len(Q) else ''))
        if len(allp) == need == len(Q): why.append('份数是对的，只是挪了：看过没错就加 --认挪')
    return hit, '；'.join(why), abs(have - need) + len(mixed), have


def same_spot(g, Q):
    """网格改了名？找站在同一处、份数也一样的节点，好告诉人现在叫什么"""
    L = [i for i in range(len(g.N)) if 'mesh' in g.N[i] and len(P := g.places(i)) == len(Q) and None not in pair(P, Q)]
    return '。同一处现在是' + '、'.join('节点「%s」（网格 %s）' % (g.name(i), stem(g.mesh(i))) for i in L[:3]) + '：要是同一样东西，只是网格改了名，就把新网格名加进规则表这一条的「网格」' if L else ''


def match(g, rules, tier, loose=False, eds=['新']):
    """回：(改名 {节点号: 新名}, 名单, 毛病, 提醒, 像哪一版)"""
    byname = {}
    for i in range(len(g.N)):
        if 'mesh' in g.N[i]: byname.setdefault(stem(g.mesh(i)), []).append(i)
    ok, no = {}, {}
    for again in (False, True):  # 先认齐的；没认齐的，再拿没人要的节点去对一遍
        taken = {i for q in ok.values() for i in q[0]}; no = {}
        for r in rules:
            if r['名'] in ok: continue
            for w in r['认']:
                hit, why, d, have = try_one(g, byname, w, tier, loose and again, taken)
                if not why or why[0] in '~+':
                    if r['名'] not in ok: ok[r['名']] = (hit, why, set())
                    ok[r['名']][2].update(w['哪版']); continue  # 几版都对得上，就都算
                if r['名'] not in no or d < no[r['名']][1]: no[r['名']] = (why, d, have)
    # 缺件准不准许，看整块像哪一版：认出来的件全都属于那一版才算；都不纯就按最新的一版要求
    lack = lambda r, v: ((r.get('没有') or {}).get(v) or {}).get(tier)
    wrong = lambda v: [r for r in rules if r['名'] not in ok and (no[r['名']][2] or not lack(r, v))]
    pure = [v for v in eds if all(v in q[2] for q in ok.values())] or eds[:1]; ed = min(pure, key=lambda v: (len(wrong(v)), eds.index(v)))
    new, roll, bad, note, owner = {}, {}, [], [], {}
    for r in wrong(ed):
        why, d, have = no[r['名']]; like = [] if d < 9e9 or '不见了' in why else difflib.get_close_matches(stem(r['认'][0]['网格'][0]), list(byname), 3, 0.6)
        bad.append('%s（%s）：%s%s' % (r['名'], r.get('是什么', ''), why, (same_spot(g, r['认'][0]['位置']) if d == 9e9 else '') or ('。名字像的有：' + '、'.join(like) if like else '')))
    for r in rules:
        nm = r['名']
        if nm not in ok:
            if r not in wrong(ed): note.append('%s 这一档没有：%s%s' % (nm, lack(r, ed), '' if no[nm][1] == 9e9 else '（别处有同名的网格，没动它）'))
            continue
        hit, why, _ = ok[nm]; roll[nm] = []
        if why: note.append('%s：%s%s' % (nm, why[1:], '。互动表里的位置要跟着改' if why[0] == '~' else ''))
        for k, i in enumerate(sorted(hit, key=lambda i: min(hit[i]))):
            if i in owner: bad.append('节点「%s」同时对上两样：%s 和 %s' % (g.name(i), owner[i], nm)); continue
            owner[i] = nm; new[i] = nm if k == 0 else '%s~%d' % (nm, k + 1); roll[nm].append({'节点': new[i], '原名': g.name(i), '第几份': hit[i]})
    fin = {}  # 改完有没有重名
    for i in range(len(g.N)): fin.setdefault(new.get(i, g.name(i)), []).append(i)
    for nm in sorted(set(new.values())):
        if len(fin[nm]) > 1: bad.append('改完重名：%s 有 %d 个（原来叫 %s）' % (nm, len(fin[nm]), '、'.join('「%s」' % g.name(k) for k in fin[nm])))
    return new, roll, bad, note, ed


# ------------------------------------------------------------------ 写
def write(g, new, out):
    """只换名字那几个字，JSON 段补空格到 4 的倍数，后面的数据一块块照抄。写完自己核一遍。"""
    ch = [(g.span[i], nm) for i, nm in sorted(new.items(), key=lambda q: g.span[q[0]][0]) if nm != g.name(i)]; t, L, k = g.text, [], 0
    for (a, b), nm in ch:
        q = json.dumps(nm, ensure_ascii=False); L += [t[k:a], q if b is not None else '"name":%s%s' % (q, '' if t[WS.match(t, a).end()] == '}' else ',')]; k = a if b is None else b
    body = g.raw if not ch else (''.join(L) + t[k:].rstrip(' \t\r\n\0')).encode('utf-8'); body += b' ' * (-len(body) % 4)
    size = os.path.getsize(g.path); tail = size - g.rest; tmp = out + '.new'; h1, h2 = hashlib.sha256(), hashlib.sha256()
    with open(tmp, 'wb') as o:
        o.write(b'glTF' + struct.pack('<IIII', g.ver, 20 + len(body) + tail, len(body), 0x4E4F534A) + body); g.f.seek(g.rest)
        while True:
            b = g.f.read(1 << 22)
            if not b: break
            h1.update(b); o.write(b)
        o.flush(); os.fsync(o.fileno())
    c = Glb(tmp); c.f.seek(c.rest)
    while True:
        b = c.f.read(1 << 22)
        if not b: break
        h2.update(b)
    want = [dict(n, name=new[i]) if i in new else n for i, n in enumerate(g.N)]; ok = h1.digest() == h2.digest() and c.total == os.path.getsize(tmp) and c.N == want and all(c.J[k] == g.J[k] for k in g.J if k != 'nodes'); c.f.close()
    if not ok: os.remove(tmp); raise Bad('写完自己核没过，没留下输出文件')
    os.replace(tmp, out); return len(ch)


def one(b, tier, src, out, R, loose=False, roll_to=None):
    """跑一份。回退出码"""
    head = '[%s %s]' % (b, tier)
    if b not in R['块']: print(head, '✗ 规则表里没有这块。认得的：' + '、'.join(R['块'])); return 2
    if out and os.path.exists(out) and os.path.exists(src) and os.path.samefile(src, out): print(head, '✗ 输入和输出是同一个文件。请写到别的夹子，原件不动'); return 2
    rules = [r for r in R['固定名'] if r['块'] == b]
    try:
        if out: os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        g = Glb(src); own = {k: sum(n.get('name', '').startswith((k + '_', k + '.')) for n in g.N) for k in R['块']}; top = max(own, key=own.get)
        if own[top] > own[b]: print(head, '✗ 拿错文件了？里面多半是 %s 的件（%d 个），%s 的只有 %d 个：%s' % (top, own[top], b, own[b], src)); return 2
        new, roll, bad, note, ed = match(g, rules, tier, loose, R['块'][b].get('版') or ['新'])
        for q in note: print(head, '·', q)
        if bad:
            for q in bad: print(head, '✗', q)
            print(head, '停下了：%d 处不对，没写输出文件' % len(bad)); return 1
        n = write(g, new, out) if out else 0; g.f.close()
    except (Bad, OSError) as e: print(head, '✗ 读不了：%s' % e); return 3
    if roll_to: json.dump(roll, open(roll_to + '.new', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); os.replace(roll_to + '.new', roll_to)
    if not rules: print(head, '这块没有要改名的件%s' % ('，原样抄了一份' if out else '')); return 0
    many = ['%s 拆成 %d 个' % (k, len(v)) for k, v in roll.items() if len(v) > 1]
    print(head, '好了（像「%s」这版）：%d 样、%d 个节点%s%s' % (ed, len(roll), len(new), '，这次改了 %d 个名字' % n if out else '（只查，没写）', '；' + '、'.join(many) if many else '')); return 0


def main():
    ap = argparse.ArgumentParser(add_help=False); ap.add_argument('块', nargs='?'); ap.add_argument('档', nargs='?'); ap.add_argument('输入', nargs='?'); ap.add_argument('输出', nargs='?')
    ap.add_argument('--只查', action='store_true'); ap.add_argument('--认挪', action='store_true'); ap.add_argument('--名单'); ap.add_argument('--块', dest='挑'); ap.add_argument('--规则', default=RULES); ap.add_argument('-h', '--help', action='store_true'); a = ap.parse_args()
    if a.help or not a.块: print(__doc__); return 0 if a.help else 2
    R = json.load(open(a.规则, encoding='utf-8'))
    if a.块 != '全部':
        if not a.输入 or a.档 not in TIER or not (a.输出 or a.只查): print(__doc__); return 2
        return one(a.块, TIER[a.档], a.输入, None if a.只查 else a.输出, R, a.认挪, a.名单)
    src, dst = a.档, a.输入; pick = a.挑.split(',') if a.挑 else list(R['块'])  # 全部 <输入夹> <输出夹>
    if not src or not (dst or a.只查) or set(pick) - set(R['块']): print(__doc__); return 2
    res = {}
    for b in pick:
        for t in ('电脑', '手机'):
            f = b + ('-手机' if t == '手机' else '') + '.glb'; p = os.path.join(src, f)
            if not os.path.exists(p): print('[%s %s] · 夹子里没有 %s，跳过' % (b, t, f)); continue
            o = None if a.只查 else os.path.join(dst, f); k = res[b, t] = one(b, t, p, o, R, a.认挪)
            if k and o and os.path.exists(o): os.replace(o, o + '.上次的别用'); print('[%s %s] · 输出夹里那份是上一次的，已改名叫 %s.上次的别用' % (b, t, f))
    bad = ['%s %s' % k for k, v in res.items() if v]; print('一共 %d 份：好 %d，停下 %d%s' % (len(res), len(res) - len(bad), len(bad), '（' + '、'.join(bad) + '）' if bad else '')); return max(res.values(), default=3)


if __name__ == '__main__': sys.exit(main())

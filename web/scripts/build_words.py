#!/usr/bin/env python3
"""「你说的每句话在哪里」页的数据：把孩子原话一句句切开，对到心愿（总图 wishes），再对到全景、效果图、平面图。

读：00-设计/孩子原话.md、00-设计/master_plan.json、web/public/data/media.json、web/public/data/plans/plans.json
写：web/public/data/words.json（先写 .new，校验后换名）

对法：
1. 原话按句号、问号切句；口头话（「继续。说完。……」）去掉。
2. 每句和 33 条心愿的 child_zh 比二字组重合，取分最高的 1–2 条；对不上的用下面 MANUAL 手动指定。
3. 心愿 → 全景：先按心愿的房间（rooms）找有图的全景点，再按模块（modules）查 MODULE_PANO 表。
4. 全景 → 效果图：效果图的 pano 字段落在这些点上的；再加心愿房间里的效果图。
5. 楼层 → 平面图：F1 一层、F2 二层、RF 屋顶、室外 总平面。
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from family_text import clean, hits  # noqa: E402

G = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
WEB = os.path.join(G, 'web')
DATA = os.path.join(WEB, 'public', 'data')

# 室外模块 → 最能看到它的全景点（按先后挑有图的）
MODULE_PANO = {
    'FTN': ['P03', 'P04', 'P44'], 'SITE_A': ['P02', 'P01', 'P03'], 'SITE_B': ['P41', 'P40', 'P05'],
    'PLAY': ['P07', 'P06'], 'ZOO': ['P52', 'P60', 'P55', 'P53'], 'SITE_C': ['P43', 'P45', 'P46'],
    'ROOF': ['P71', 'P70'], 'ATR': ['P11', 'P30', 'P70'], 'KID': ['P32'], 'RAIN': ['P65'],
    'SHELL_A': ['P43', 'P02', 'P05'], 'SHELL_B': ['P43', 'P05'], 'F1A': ['P12', 'P15'], 'F1B': ['P14', 'P17'],
    'F1C': ['P10', 'P11'], 'F2L': ['P36', 'P65'], 'F2RA': ['P35', 'P63'], 'F2RB': ['P35', 'P63'],
}
# 自动对不准的句子：句子里的关键词 → 心愿号
MANUAL = [
    ('三D', ['W01']), ('西式氛围', ['W03']), ('白色砖头', ['W06']), ('大铁门', ['W07']), ('停车场', ['W08']),
    ('城堡的形状', ['W09']), ('餐厅和厨房', ['W10']), ('打闹', ['W11']), ('旋转楼梯', ['W12']),
    ('卧室', ['W13']), ('琴房', ['W14']), ('无边泳池。', ['W15']), ('镂空', ['W15']), ('透明的电梯', ['W16']), ('直通最顶层', ['W16']),
    ('玻璃做的', ['W17']), ('亚马逊', ['W18']), ('塑料花', ['W18']), ('杂物', ['W19']), ('厕所', ['W20']),
    ('非常美丽', ['W21']), ('六个房间', ['W22']), ('外婆外公', ['W22']), ('双层', ['W23']), ('工作学习', ['W23']),
    ('玩偶', ['W24']), ('绿色系的。', ['W25']), ('圆明园', ['W25']), ('凉快', ['W26']), ('过山车', ['W27']),
    ('游乐场在第一层', ['W27']), ('梦幻的房子', ['W28']), ('小动物', ['W29']), ('房子里要有一个', ['W30']),
    ('很大很大', ['W31']), ('动物园', ['W32']), ('羊驼', ['W32']), ('小猫', ['W32']), ('鱼类', ['W32', 'W33']), ('大泳池，里头装着鱼', ['W33']),
    ('大喷泉，是那种西式', ['W02']), ('花坛，花坛', ['W04', 'W05']), ('小路', ['W05']), ('房间想象', ['W23']), ('好玩一点', ['W23']),
    ('第二层右手边', ['W22']), ('一层那个喷泉旁边', ['W27']), ('我的房间里刚进去', ['W23']), ('改一个地方', ['W25']),
]
OUTDOOR = {'FTN', 'SITE_A', 'SITE_B', 'SITE_C', 'PLAY', 'ZOO'}
# 心愿另配的页面（冬暖夏凉有专门的剖面图页）
EXTRA = {'W26': [{'href': '#/climate', 'title_zh': '夏天、冬天两张剖面图'}]}
FILLER = re.compile(r'^(继续|说完|你先别暂停，我来继续给你补充)$')
LEVEL_PLAN = {'F1': '一层', 'F2': '二层', 'RF': '屋顶', 'SITE': '总平面'}
# 前后改口：按句子里的字找，不按句号（原话文件再改也跟得上）。kind=改了 / 改成 / 说了一半
CHANGES = [
    {'find': '整个就要绿色系', 'kind': '后来改了', 'to_find': '不要绿色系', 'note_zh': '孩子后来改口了：房间不要绿色系，要像圆明园一样。'},
    {'find': '我改一个地方', 'kind': '改口', 'to_find': '不要绿色系', 'note_zh': '下一句就是改的地方。'},
    {'find': '不要绿色系', 'kind': '改成', 'to_find': '整个就要绿色系', 'note_zh': '这句改掉了前面说的「绿色系」，我们照这句做。'},
    {'find': '房子里要有一个', 'kind': '说了一半', 'to_find': None, 'note_zh': '这句先说「房子里要有一个」，没说完就改说外面的大花园。我们两头都做了：屋里有小森林宠物角和雨林房，屋外有很大的花园。'},
]


def bigrams(s):
    s = re.sub(r'[\s，。、「」：；！？…（）()]', '', s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def main():
    raw = open(os.path.join(G, '00-设计', '孩子原话.md'), encoding='utf-8').read()
    body = raw.split('\n## ')[0].split('\n', 1)[1].strip()
    sents = [x.strip() for x in re.split(r'(?<=[。？！])', body) if x.strip()]
    sents = [x for x in sents if not FILLER.match(x.rstrip('。'))]
    plan = json.load(open(os.path.join(G, '00-设计', 'master_plan.json'), encoding='utf-8'))
    media = json.load(open(os.path.join(DATA, 'media.json'), encoding='utf-8'))
    plans = json.load(open(os.path.join(DATA, 'plans', 'plans.json'), encoding='utf-8')).get('items', [])
    wishes = {w['id']: w for w in plan['wishes']}
    room_level = {r['id']: r['level'] for r in plan.get('rooms', [])}
    panos = {p['id']: p for p in media['panos']}
    has_img = {k for k, p in panos.items() if p.get('files', {}).get('m')}
    renders = media['renders']

    items, unmatched = [], []
    for i, s in enumerate(sents):
        ids = []
        for key, ws in MANUAL:
            if key in s:
                ids += [w for w in ws if w not in ids]
        if not ids:
            b = bigrams(s)
            scored = sorted(((len(b & bigrams(w['child_zh'])) / max(1, len(bigrams(w['child_zh']))), wid) for wid, w in wishes.items()), reverse=True)
            ids = [wid for sc, wid in scored[:2] if sc >= 0.34]
        if not ids:
            unmatched.append(s)
        pano_ids, levels = [], []
        for wid in ids:
            w = wishes[wid]
            for r in w.get('rooms', []):
                for p in media['panos']:
                    if p['room'] == r and p['id'] not in pano_ids:
                        pano_ids.append(p['id'])
                lv = room_level.get(r)
                if lv and lv not in levels:
                    levels.append(lv)
            for m in w.get('modules', []):
                for pid in MODULE_PANO.get(m, []):
                    if pid not in pano_ids:
                        pano_ids.append(pid)
            if not w.get('rooms') or OUTDOOR & set(w.get('modules', [])):
                levels.append('SITE')
        with_img = [p for p in pano_ids if p in has_img][:4]
        rs = []
        for r in renders:
            if r.get('files') and r.get('pano') in pano_ids[:6] and r['id'] not in rs:
                rs.append(r['id'])
        plan_links = []
        for lv in dict.fromkeys(levels):
            t = LEVEL_PLAN.get(lv)
            if t and any(t in it['title'] for it in plans):
                plan_links.append({'level': lv, 'title': t})
        items.append({
            'n': i + 1, 'said_zh': s, 'wishes': ids,
            'design_zh': [clean(wishes[w]['design_zh']) for w in ids], 'change': [wishes[w]['change'] for w in ids],
            'why_zh': [clean(wishes[w].get('why_zh', '')) for w in ids],
            'panos': [{'id': p, 'name_zh': panos[p]['name_zh'], 'thumb': panos[p]['files'].get('thumb')} for p in with_img],
            'panos_coming': [p for p in pano_ids if p not in has_img and p in panos][:3],
            'renders': [{'id': r['id'], 'name_zh': r['name_zh'], 'thumb': r['files'].get('thumb')} for r in renders if r['id'] in rs[:3]],
            'plans': plan_links,
            'pages': [x for wid in ids for x in EXTRA.get(wid, [])],
        })
    # 前后改口
    def find_n(key):
        return next((it['n'] for it in items if key and key in it['said_zh']), None)
    for c in CHANGES:
        n = find_n(c['find'])
        if n:
            it = items[n - 1]
            it['change_note'] = {'kind': c['kind'], 'to': find_n(c['to_find']), 'note_zh': c['note_zh']}
    out = {
        'version': media.get('version'), 'generator': 'web/scripts/build_words.py',
        'source': '00-设计/孩子原话.md', 'count': len(items), 'unmatched': unmatched, 'items': items,
    }
    dst = os.path.join(DATA, 'words.json')
    with open(dst + '.new', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    json.load(open(dst + '.new', encoding='utf-8'))
    os.replace(dst + '.new', dst)
    os.chmod(dst, 0o644)
    write_family(plan, wishes, items)
    no_target = [it['n'] for it in items if not it['panos'] and not it['renders'] and not it['plans'] and not it['pages']]
    print(f'[原话] {len(items)} 句；对上心愿 {sum(1 for it in items if it["wishes"])} 句；对不上 {len(unmatched)} 句；没有可跳的 {len(no_target)} 句 {no_target}')
    for s in unmatched:
        print('  对不上：', s)
    return 0


def write_family(plan, wishes, items):
    """房间、景点说明框给家人看的文字：这间有什么、孩子原话（照原文）、我们补了什么。写 data/family.json"""
    scene = json.load(open(os.path.join(DATA, 'scene.json'), encoding='utf-8'))
    prooms = {r['id']: r for r in plan.get('rooms', [])}
    rooms = {}
    for r in scene.get('rooms', []):
        wids = r.get('wish_ids') or prooms.get(r['id'], {}).get('wish_ids') or []
        has = clean(r.get('style_zh')) or clean(r.get('intro_zh'))
        # 孩子原话：每条心愿挑一句（改口后的那句优先；被改掉的、「我改一个地方」这种不挑；其余挑话最多的），
        # 越专指这间的心愿越先挑，最多 3 句，按原话先后排
        pick = []
        for w in sorted(wids, key=lambda w: len(wishes.get(w, {}).get('rooms', [])) or 99):
            cands = [it for it in items if w in it['wishes'] and it['n'] not in pick
                     and (it.get('change_note') or {}).get('kind') not in ('后来改了', '改口')]
            if not cands:
                continue
            best = max(cands, key=lambda it: ((it.get('change_note') or {}).get('kind') == '改成', len(it['said_zh'])))
            pick.append(best['n'])
            if len(pick) == 3:
                break
        pick.sort()
        said = [{'n': n, 'text': items[n - 1]['said_zh']} for n in pick]
        added = []
        for w in wids:
            ww = wishes.get(w)
            if not ww or ww.get('change') not in ('新增', '调整'):
                continue
            d, why = clean(ww.get('design_zh')), clean(ww.get('why_zh'))
            if d:
                added.append(('调整：' if ww['change'] == '调整' else '补了：') + d + (f'（{why}）' if why and ww['change'] == '调整' else ''))
        rooms[r['id']] = {'name_zh': r.get('name_zh'), 'area_m2': r.get('area_m2'), 'has_zh': has, 'said': said, 'added': added[:3]}
    pois = {p['id']: {'name_zh': p.get('name_zh'), 'has_zh': clean(p.get('intro_zh'))} for p in scene.get('pois', [])}
    left = [(k, x) for k, v in rooms.items() for x in hits(v['has_zh']) + [h for a in v['added'] for h in hits(a)]]
    left += [(k, x) for k, v in pois.items() for x in hits(v['has_zh'])]
    dst = os.path.join(DATA, 'family.json')
    with open(dst + '.new', 'w', encoding='utf-8') as f:
        json.dump({'generator': 'web/scripts/build_words.py', 'rooms': rooms, 'pois': pois}, f, ensure_ascii=False, indent=1)
    json.load(open(dst + '.new', encoding='utf-8'))
    os.replace(dst + '.new', dst)
    os.chmod(dst, 0o644)
    print(f'[说明框] 房间 {len(rooms)}、景点 {len(pois)}；有孩子原话的房间 {sum(1 for v in rooms.values() if v["said"])}；剩下的注记 {len(left)} 处', left[:5])


if __name__ == '__main__':
    sys.exit(main())

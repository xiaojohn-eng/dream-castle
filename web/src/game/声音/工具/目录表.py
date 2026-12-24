# 把 _原料/成品/ 里的 mp3 拼成大包，写 目录.js（模块用）、来源.json、_原料/量数.json
import os, json, hashlib, re
# 没写的都按组走：[默认音量, 听得见多远（米）]
VOL = {'步_石板': (.34, 16), '步_草': (.26, 14), '步_木': (.32, 16), '步_地毯': (.26, 12), '步_水': (.40, 20), '步_玻璃': (.28, 16), '步_碎石': (.30, 16), '跳': (.30, 20), '落地': (.42, 20), '重落地': (.7, 28), '滚': (.36, 20), '扑': (.42, 22), '撞翻': (.75, 32), '撞墙': (.5, 20), '撞人': (.55, 24), '爬起来': (.4, 18), '滑行': (.35, 18), '回来': (.5, 18),
       '窸窣': (.16, 8), '斗篷': (.17, 9), '拍手': (.5, 22), '牵手': (.4, 14)}
MOUTH = {'笑': (.5, 26), '哇': (.5, 28), '惊': (.55, 28), '哭': (.5, 26), '累': (.4, 16), '赢': (.6, 30), '哎哟': (.5, 26), '嘿': (.42, 22), '耶呼': (.6, 40), '咦': (.42, 18), '用力': (.42, 18), '嗝': (.45, 16), '哆嗦': (.4, 16), '呼噜': (.32, 12)}
for _w in ('小孩', '妈妈', '爸爸', '爷爷'): VOL.update({f'{_w}_{k}': v for k, v in MOUTH.items()})
GRP = {'小人': (.5, 22), '界面': (.5, 20), '道具': (.55, 22), '水': (.5, 26), '乐器': (.8, 32), '游乐场': (.6, 45), '动物': (.5, 26), '更多': (.45, 20), '小曲': (.5, 16), '音乐': (1, 0)}
FIRST = {'小人', '界面'}  # 这两组整个放进「先下」；道具里最常用的也放进去
FIRST_NAMES = ('抱起', '扔出', '枕头打中', '弹跳床', '开门', '关门', '入水', '按钮')
SELF = {'来源': '用程序自己合成', '作者': '本项目自制', '许可': '自有，可随意使用', '网址': ''}
stem = lambda n: re.sub(r'\d+$', '', n)


def build(FIN, PUB, ME, PRE):
    allm, order = {}, []
    for g in GRP:
        p = os.path.join(FIN, g + '.json')
        if os.path.exists(p):
            for n, v in json.load(open(p)).items(): allm[n] = {**v, '组': g}
    packs = {}
    for n, v in allm.items():
        g = v['组']; k = '大人嗓音' if n[:2] in ('妈妈', '爸爸', '爷爷') else '先下' if g in FIRST or (stem(n) in FIRST_NAMES) else v['inst'] if v.get('kind') == 'note' else ('曲_' + n if g in ('音乐', '小曲') else g); packs.setdefault(k, []).append(n)
    snd, files, srcs = {}, {}, []
    for k, ns in packs.items():
        blob = b''; ent = []
        for n in ns: b = open(os.path.join(FIN, n + '.mp3'), 'rb').read(); ent.append((n, len(blob), len(b))); blob += b
        h = hashlib.sha256(blob).hexdigest()[:8]; one = len(ns) == 1; fn = k + ('.mp3' if one else '.bin'); open(os.path.join(PUB, fn), 'wb').write(blob); files[k] = [fn, len(blob), h]
        for n, o, l in ent:
            v = allm[n]; vol, far = VOL.get(stem(n), GRP[v['组']]); vol = v.get('vol', vol); far = v.get('far', far); snd[n] = [k, o, l, vol, far, round(v['秒'], 4)] + ([round(PRE, 4)] if v['循环'] else [])
            srcs.append({'声音': n, '在哪个文件': fn, **(v.get('src') or SELF)})
    for f in os.listdir(PUB):  # 上一版留下的、这一版没有的大包，是本脚本自己写的，去掉
        if f.endswith(('.bin', '.mp3')) and f not in {x[0] for x in files.values()}: os.remove(os.path.join(PUB, f))
    inst = {}
    for n, v in allm.items():
        if v.get('kind') == 'note' and v.get('root') is not None: inst.setdefault(v['inst'], []).append([round(v['root'], 4), n])
    for a in inst.values(): a.sort()
    try: from 做_乐器 import HOLD
    except Exception: HOLD = {}
    J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
    out = '// 自动生成（工具/目录表.py），别手改。音：名字 → [包, 起点, 字节, 音量, 听得见多远, 秒, 循环起点?]\nexport default {\n包:' + J(files) + ',\n音:{\n' + ',\n'.join(f'{J(n)}:{J(v)}' for n, v in snd.items()) + '\n},\n琴:' + J(inst) + ',\n托:' + J(HOLD) + '\n};\n'
    p = os.path.join(ME, '目录.js'); open(p + '.new', 'w').write(out); os.replace(p + '.new', p)
    json.dump({'说明': '每个声音从哪来、谁做的、什么许可。', '声音': srcs}, open(os.path.join(PUB, '来源.json'), 'w'), ensure_ascii=False, indent=1); json.dump(allm, open(os.path.join(FIN, '..', '量数.json'), 'w'), ensure_ascii=False, indent=0)
    for f in os.listdir(PUB): os.chmod(os.path.join(PUB, f), 0o644)
    t = sum(f[1] for f in files.values()); print('声音', len(snd), '个；共', round(t / 1048576, 2), 'MB；先下', files['先下'][1] // 1024, 'KB'); print({k: f[1] // 1024 for k, f in files.items()}); assert t <= 7 * 1048576 and files['先下'][1] <= 600 * 1024, '太大了'

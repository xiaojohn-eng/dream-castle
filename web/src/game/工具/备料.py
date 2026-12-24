#!/usr/bin/env python3
"""备料：加一个人、换动作、换碰撞以后，跑这一条就够。变了什么重做什么，没变的不动。

  python3 备料.py            变了的重做，放进 数据/先后/
  python3 备料.py --核       只看有没有该重做的；有就退 1（上线前跑这个）
  python3 备料.py --全       全部重做

它管四样：
  数据/world-col.bin                 → 片-*.bin、片表.json          （切碰撞.mjs）
  数据/人物/motions.glb、motions.json → 动作-先、动作-后、人物表、身材-<人>（切动作.mjs）
  数据/人物/<人>-phone.glb            → <人>-小.glb，一人一份         （压小份.mjs）
  开场.js、人物.js                    → 开门.json                    （取开门.mjs）
"""
import hashlib, json, os, re, shutil, subprocess, sys
G = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = G + '/数据/'; X = D + '先后/'; P = D + '人物/'; T = G + '/工具/'
S = os.path.abspath(G + '/../../.备料') + '/'; LIB = os.path.abspath(G + '/../../../合装/压缩/工具'); 记 = X + '来路.json'
sha = lambda f: hashlib.sha256(open(f, 'rb').read()).hexdigest()[:12]
def 人们():
    """人物夹子里有谁：手机档有就用手机档。motions 不是人"""
    L = {}
    for f in sorted(os.listdir(P)):
        m = re.fullmatch(r'([a-z]+)(-phone)?\.glb', f)
        if m and m[1] != 'motions' and (m[2] or m[1] not in L): L[m[1]] = P + f
    return L
def 单子():
    L = {'碰撞': ([D + 'world-col.bin'], '切碰撞.mjs', ['片表.json']), '动作': ([P + 'motions.glb', P + 'motions.json'], '切动作.mjs', ['动作-先.glb', '动作-后.glb', '人物表.json'])}
    for n, f in 人们().items(): L['小份 ' + n] = ([f], '压小份.mjs', [n + '-小.glb'])
    return {k: {'入': i, '工具': t, '出': o, '印': '+'.join(map(sha, i + [T + t]))} for k, (i, t, o) in L.items()}
def main():
    a = sys.argv[1:]; L = 单子(); old = json.load(open(记, encoding='utf-8')) if os.path.exists(记) else {}
    todo = [k for k, q in L.items() if '--全' in a or old.get(k) != q['印'] or any(not os.path.exists(X + o) for o in q['出'])]
    if '--核' in a:
        print('要重做：' + '、'.join(todo) + '。跑一遍 备料.py' if todo else f'都是新的：{len(L)} 样，{len(人们())} 个人'); return 1 if todo else 0
    if todo:
        shutil.rmtree(S + '出', ignore_errors=True) if S.endswith('/.备料/') else None
        for d in ('入', '出'): os.makedirs(S + d, exist_ok=True)
        cmd = ['set -e', 'mkdir -p 出']
        for k in todo:
            q = L[k]; shutil.copy2(T + q['工具'], S + q['工具']); i = []
            for f in q['入']: shutil.copy2(f, S + '入/' + os.path.basename(f)); i.append('入/' + os.path.basename(f))
            cmd.append(f"node {q['工具']} {' '.join(i)} 出" if '小份' not in k else f"LIB='{LIB}' node {q['工具']} {i[0]} 出/{q['出'][0]} 256")
        open(S + '跑.sh', 'w', encoding='utf-8').write('\n'.join(cmd) + '\n'); print('重做：', '、'.join(todo), flush=True)
        r = subprocess.run(['bash', '跑.sh'], cwd=S)
        if r.returncode: print('没做成，数据/先后/ 一个字没动'); return 1
        got = [f for f in sorted(os.listdir(S + '出')) if f != '身材-designer.json']; miss = [o for k in todo for o in L[k]['出'] if o not in got]
        if miss: print('少了', miss, '，没放进去'); return 1
        for f in got: shutil.copy2(S + '出/' + f, X + f)
        old.update({k: L[k]['印'] for k in todo}); old = {k: v for k, v in old.items() if k in L}; json.dump(old, open(记, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    r = subprocess.run(['nice', '-n', '10', 'node', T + '取开门.mjs', G, X + '开门.json.new'], capture_output=True, text=True); print((r.stdout + r.stderr).strip()[-300:])
    if r.returncode or not os.path.exists(X + '开门.json.new'): return 1
    os.replace(X + '开门.json.new', X + '开门.json')
    # 每个人都齐不齐
    t = json.load(open(X + '人物表.json', encoding='utf-8')); ids = {p.get('id') for p in t['people'].values()}; bad = 0
    for n in 人们():
        no = [w for w, v in (('小份', os.path.exists(X + n + '-小.glb')), ('人物表里的一行', n in ids), ('身材', n == 'designer' or os.path.exists(X + f'身材-{n}.json'))) if not v]; bad += bool(no); print(f'{n}：' + ('少 ' + '、'.join(no) if no else f"齐，小份 {os.path.getsize(X + n + '-小.glb') // 1000} KB"))
    print('好了。接着打包，最后跑 切段.mjs' if not bad else f'{bad} 个人没齐'); return 1 if bad else 0
if __name__ == '__main__': sys.exit(main())

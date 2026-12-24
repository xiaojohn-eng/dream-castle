# python 单曲.py 城堡里 → 只重合一首背景曲
import sys, os, json
n = sys.argv[1]; os.environ['只做'] = n
import 打包 as P, 做_音乐 as M
p = os.path.join(P.FIN, '音乐.json'); d = json.load(open(p)); d.update(P.one((k, x, {**M.META[k], 'loop': 1})) for k, x in M.LOOP.items()); json.dump(d, open(p, 'w'), ensure_ascii=False, indent=0); print(n, d[n])

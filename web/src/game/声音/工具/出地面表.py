# 从总图出「脚下是什么」小表 → 地面.js（three 坐标：x 不变，z = -总图的 y）
import json, os, hashlib
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.abspath(os.path.join(H, '..', '..', '..', '..', '..', '00-设计', 'master_plan.json')); raw = open(P, 'rb').read(); d = json.loads(raw); o = d['outdoor']
f = lambda v: round(v, 1) + 0.0
poly = lambda p: [[f(a[0]), f(-a[1])] for a in p]
def mat(s):
    for m, ws in (('地毯', ('软木', '软垫', '地毯', 'EPDM')), ('玻璃', ('玻璃',)), ('木', ('木',)), ('碎石', ('碎石', '白沙'))):
        if any(w in s for w in ws): return m
    return '石板'
rooms = {'F1': [], 'F2': [], 'RF': []}
for r in d['rooms']: rooms[r['level']].append([mat(r['floor_finish']), poly(r['polygon'])])
areas = [['石板', poly(o[k]['polygon'])] for k in ('arrival_court', 'garage', 'parking')] + [['地毯', poly(o['playground']['polygon'])]]
pool = o['fish_pool']['polygon']; xs = [p[0] for p in pool]; ys = [p[1] for p in pool]; areas.append(['石板', poly([[max(xs) + 5, min(ys) - 4], [max(xs) + 5, max(ys) + 6], [min(xs) - 5, max(ys) + 6], [min(xs) - 5, min(ys) - 4]])])
c = o['fountain']['center']; circ = [[c[0], -c[1], o['fountain']['basin_radius'] + 4.5, '石板']]
way = []
def add(q, m=None):
    if q.get('centerline') and q.get('width'): way.append([m or mat(q.get('surface', '石板')), f(q['width'] / 2), poly(q['centerline'])])
add(o['driveway']); add(o['service_road'], '碎石')
for q in o['driveway_branches'] + o['paths'] + o['zoo'].get('paths', []): add(q)
for b in o['flowerbeds']:
    for q in b.get('inner_paths', []): add(q)
for q in (o.get('garden') or {}).get('paths', []): add(q)
J = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))
out = f'''// 自动生成（工具/出地面表.py，总图 {hashlib.sha256(raw).hexdigest()[:8]}），别手改。脚下是什么料：matAt(x, y, z)，用 three 的坐标，y 是脚底高
const R = {J(rooms)}, A = {J(areas)}, C = {J(circ)}, W = {J(way)};
const inP = (x, z, p) => {{ let c = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) {{ const a = p[i], b = p[j]; if (a[1] > z !== b[1] > z && x < ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]) + a[0]) c = !c; }} return c; }};
const near = (x, z, l, w) => {{ for (let i = 1; i < l.length; i++) {{ const [ax, az] = l[i - 1], bx = l[i][0] - ax, bz = l[i][1] - az, t = Math.max(0, Math.min(1, ((x - ax) * bx + (z - az) * bz) / (bx * bx + bz * bz || 1))); if ((x - ax - bx * t) ** 2 + (z - az - bz * t) ** 2 < w * w) return true; }} return false; }};
export function roomAt(x, y, z) {{ const l = y > 8.6 ? 'RF' : y > 4 ? 'F2' : y > -1 ? 'F1' : ''; for (const r of R[l] || []) if (inP(x, z, r[1])) return [l, r[0]]; return null; }}
export function matAt(x, y, z) {{ const r = roomAt(x, y, z); if (r) return r[1]; if (y > 1.2) return y > 4 ? '石板' : '木'; for (const [a, b, q, m] of C) if ((x - a) ** 2 + (z - b) ** 2 < q * q) return m; for (const a of A) if (inP(x, z, a[1])) return a[0]; for (const w of W) if (near(x, z, w[2], w[1])) return w[0]; return '草'; }}
'''
p = os.path.join(H, '..', '地面.js'); open(p + '.new', 'w', encoding='utf-8').write(out); os.replace(p + '.new', p); print(len(out) // 1024, 'KB', {k: len(v) for k, v in rooms.items()}, len(way), '条路')

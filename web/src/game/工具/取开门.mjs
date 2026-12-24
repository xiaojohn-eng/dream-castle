// 开门页要用的东西，从 开场.js、人物.js 里取出来存成一小份：城堡白线、铅笔、小手、八个人的次序和样子。那边改了就再跑一次，两边不会走样。
//   node 取开门.mjs <game 夹子> <出.json>
import fs from 'node:fs'; import path from 'node:path';
const [G, out] = process.argv.slice(2); if (!out) { console.error('用法：node 取开门.mjs <game 夹子> <出.json>'); process.exit(2); }
const t = fs.readFileSync(path.join(G, '开场.js'), 'utf8'), p = fs.readFileSync(path.join(G, '人物.js'), 'utf8'), M = JSON.parse(fs.readFileSync(path.join(G, '数据/人物/motions.json'), 'utf8'));
const cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i); if (i < 0 || j < 0) { console.error('找不到', a); process.exit(1); } return s.slice(i, j); }, run = (c) => new Function(c)(); // 只跑自家源码里的这几句：画线、几张表
const lines = run(`${cut(t, 'function castleLines()', 'const HAND')}; return castleLines();`), hand = run(`${cut(t, 'const HAND', 'const PEN')}; return HAND;`), pen = run(`${cut(t, 'const PEN', 'const btn')}; return PEN;`), rows = run(`${cut(t, 'const ROWS', '//')}; return ROWS;`), people = run(`${cut(p, 'export const PEOPLE', 'const TINT').replace('export ', '')}; return PEOPLE;`), looks = run(`return ${/Object\.entries\((\{[^}]+\})\)/.exec(cut(t, 'const LOOKS', 'const ROWS'))[1]};`);
const 人 = people.map(([en, zh]) => ({ en, zh, 高: M.rigs[M.people[zh]?.rig]?.height || 1.1, 色: looks[en][0], 拿: looks[en][2] })), bad = 人.length !== 8 || rows.flat().length !== 8 || !/<svg/.test(lines);
const n = lines.replace(/(\d+\.\d)\d+/g, '$1'); fs.writeFileSync(out, JSON.stringify({ 说明: '由 工具/取开门.mjs 从 开场.js、人物.js 取，不要手改', 线: n, 手: hand, 笔: pen, 排: rows, 人 })); console.log('取好', (fs.statSync(out).size / 1000).toFixed(1), 'KB', 人.map((q) => q.zh).join(' ')); if (bad) process.exit(1);

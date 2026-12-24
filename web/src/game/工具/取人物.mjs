// 把做好的人物和动作拿进游戏。人物有新的，重跑一条命令就行：cd web && node src/game/工具/取人物.mjs
// 身子那边交的是中文名：<人>.glb（电脑）、<人>-手机.glb。照 char.json 里的「英文名、电脑、手机」改名：designer.glb、designer-phone.glb。char.json 里还没写到的人，照下面这张表认。
// 读：blender/out/CHAR/web/<人>.glb、<人>-手机.glb、动作.glb、动作.json、char.json、假人-<人>.glb，人物/骨架动作/换身材.js　写：web/src/game/数据/人物/、数据/假人/、换身材.js
import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), SRC = path.resolve(HERE, '../../../../blender/out/CHAR/web'), DST = path.join(HERE, '../数据/人物');
const WHO = { 小设计师: 'designer', 妹妹: 'sister', 爸爸: 'dad', 妈妈: 'mom', 外公: 'waigong', 外婆: 'waipo', 爷爷: 'yeye', 奶奶: 'nainai' }, PEOPLE = Object.values(WHO), NAME = { 'char.json': 'char.json', '动作.glb': 'motions.glb', '动作.json': 'motions.json' };
const SAID = fs.existsSync(path.join(SRC, 'char.json')) ? JSON.parse(fs.readFileSync(path.join(SRC, 'char.json')))['人物'] || {} : {};
for (const [a, id] of Object.entries(WHO)) { const c = SAID[a] || {}, b = PEOPLE.includes(c['英文名']) ? c['英文名'] : id; NAME[`假人-${a}.glb`] = `../假人/${id}.glb`; NAME[`${b}.glb`] = NAME[c['电脑'] || `${a}.glb`] = `${b}.glb`; NAME[c['手机'] || `${a}-手机.glb`] = `${b}-phone.glb`; }
const OLD = new Set(['假人.glb', '假人-外公爷爷.glb', '假人-外婆奶奶.glb']); // A 款老名字的假人，不拿
for (const d of [DST, path.join(DST, '../假人')]) fs.mkdirSync(d, { recursive: true }); const sha = (b) => crypto.createHash('sha256').update(b).digest('hex').slice(0, 8);
for (const f of fs.readdirSync(SRC)) {
  const to = NAME[f]; if (OLD.has(f)) continue; if (!to) { console.log('不认得，没拿：', f); continue; }
  const b = fs.readFileSync(path.join(SRC, f)), p = path.join(DST, to); if (f.endsWith('.glb') && b.readUInt32LE(8) !== b.length) { console.log('还没写完，没拿：', f); continue; } if (f.endsWith('.json')) JSON.parse(b);
  if (fs.existsSync(p) && sha(fs.readFileSync(p)) === sha(b)) { console.log('没变', to, sha(b)); continue; } fs.writeFileSync(p + '.new', b); fs.renameSync(p + '.new', p); console.log('拿来', to, `${(b.length / 1024).toFixed(0)} KB`, sha(b));
}
{ const a = path.resolve(HERE, '../../../../人物/骨架动作/换身材.js'), b = path.join(HERE, '../换身材.js'), t = fs.readFileSync(a); if (!fs.existsSync(b) || sha(fs.readFileSync(b)) !== sha(t)) { fs.writeFileSync(b + '.new', t); fs.renameSync(b + '.new', b); console.log('拿来 换身材.js', sha(t)); } }
const has = (n) => fs.existsSync(path.join(DST, n + '.glb')), have = PEOPLE.filter(has); console.log('人物', have.length, '/ 8', have.join(' '), '｜手机那份', have.filter((n) => has(n + '-phone')).length, '｜动作', fs.existsSync(path.join(DST, 'motions.glb')) ? '有' : '没到');

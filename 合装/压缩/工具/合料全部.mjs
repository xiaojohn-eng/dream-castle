// 合料全部.mjs <压好的包夹> <合过的放哪> <留名.json> <总表.json> [不合料的包.json] —— 每个包过一遍 合料.mjs，同名写进新夹；原包一个字节不动，退得回，下一批也不会合两遍
// 首屏那包、碰撞包照抄；不合料的包.json 里点名的也照抄（写 id 就两档都跳，写整个文件名只跳那一份，名字对不上就停）。写完当场自查（合料.mjs 的「核」），有一个不对就退 1
import fs from 'node:fs'; import path from 'node:path'; import { 合料, 核 } from './合料.mjs';
const [A, B, K, T, N] = process.argv.slice(2), keep = new Set(JSON.parse(fs.readFileSync(K, 'utf8'))), L = fs.readdirSync(A).filter((f) => f.endsWith('.glb')).sort(), o = {}, 跳 = N && fs.existsSync(N) ? JSON.parse(fs.readFileSync(N, 'utf8')) : []; let 坏 = 0;
for (const n of 跳) if (!L.some((f) => f === n || f.split('.')[0] === n)) { console.log('不合料的包里没有这个名字：' + n); process.exit(1); }
fs.rmSync(B, { recursive: true, force: true }); fs.mkdirSync(B, { recursive: true });
for (const f of L) {
  const a = fs.readFileSync(path.join(A, f)), id = f.split('.')[0], 手机 = /\.m\.glb$/.test(f); let r = { buf: a, out: { 照抄: 1 } }, c = null;
  try { if (id !== 'first' && !id.startsWith('col_') && !跳.includes(id) && !跳.includes(f)) { r = 合料(a, { id, keep, 骑: 手机 }); c = r.buf === a ? null : 核(a, r.buf, r.out.骑账); if (c?.坏数) throw new Error('自查不对 ' + JSON.stringify(c).slice(0, 300)); } }
  catch (e) { 坏++; console.log('坏', f, String(e).slice(0, 400)); continue; }
  fs.writeFileSync(path.join(B, f), r.buf); o[f] = { 料前: r.out.料前, 料后: r.out.料后, 字节前: a.length, 字节后: r.buf.length, 动了: !!c, 色差: c?.色差, 坐差: c?.坐差 };
}
fs.writeFileSync(T, JSON.stringify(o, null, 0)); const 加 = (档, k) => Object.entries(o).filter(([f]) => f.includes(`.${档}.glb`)).reduce((s, [, r]) => s + (+r[k] || 0), 0);
console.log(`合料 ${L.length} 个包，动了 ${Object.values(o).filter((r) => r.动了).length} 个，点名照抄 ${跳.length} 样，坏 ${坏}；手机料 ${加('m', '料前')} → ${加('m', '料后')}，${(加('m', '字节前') / 1e6).toFixed(1)} → ${(加('m', '字节后') / 1e6).toFixed(1)} MB；电脑料 ${加('d', '料前')} → ${加('d', '料后')}`);
process.exit(坏 ? 1 : 0);

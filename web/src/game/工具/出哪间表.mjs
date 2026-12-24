// 上线时和切段一起跑：每间屋用哪些图、多大、先下多长。游戏里的 先后.js 靠它把眼前这间排最前。
//   node 出哪间表.mjs <网页根，里头有 data/>          出 data/哪间.m.json、data/哪间.d.json；大图旁边多两截 .0.seg（先糊的）、.1.seg（补清的），整张的留着
//   node 出哪间表.mjs <网页根> --核                  只核：现在的包和表对不对得上，对不上退 1
// 换了模型、换了图，就要重出。没有这张表游戏也能玩，只是慢回原来那样。
import fs from 'node:fs'; import path from 'node:path'; import { 看图, 几层, 砍 } from '../砍图.js'; import { 招呼, 光先 } from './先招呼.mjs';
const a = process.argv.slice(2), 核 = a.includes('--核'), root = a.find((x) => !x.startsWith('--')); if (!root) { console.error('用法：node 出哪间表.mjs <网页根> [--核]'); process.exit(2); }
const sc = JSON.parse(fs.readFileSync(path.join(root, 'data/scene.json'))), 头 = (f) => { const h = fs.openSync(f, 'r'), b = Buffer.alloc(20); fs.readSync(h, b, 0, 20, 0); const j = Buffer.alloc(b.readUInt32LE(12)); fs.readSync(h, j, 0, j.length, 20); fs.closeSync(h); return JSON.parse(j); }; let bad = 0;
const 粗光 = false; // 关着，别打开：电脑、手机两档模型贴光照图的坐标不是同一套，107 张里 106 张对不上，拿手机那张顶着是花的、黑的。电脑等自家的大图到了再亮（眼前.js 的 光来、化 就用不到了）
const 跳 = new Set(), 最多跳 = 40; // 合料的小色卡：名是 ktx2，里头是一张小 PNG。看不懂就跳过，照原样下；太多就停，怕是真丢了图
for (const 档 of ['m', 'd']) {
  const 图 = new Map(), 包 = {}, 动 = new Set(), 屋 = new Set(); const 记 = (n, k) => { const q = 图.get(n) || { 底: 0, 别: 0, 外: new Set() }; if (k in q) q[k]++; 图.set(n, q); return q; };
  for (const p of sc.packages || []) {
    const f = p.files?.[档]; if (!f || p.kind === 'col' || !fs.existsSync(path.join(root, f))) continue; const g = 头(path.join(root, f)), 采 = new Map(), 里 = (p.kind === 'shell' || p.kind === 'furn') && !(g.skins || []).length, 名 = (t) => { const q = g.textures[t], i = g.images[q.extensions?.KHR_texture_basisu?.source ?? q.source]; return i?.uri && !i.uri.startsWith('data:') ? decodeURIComponent(i.uri.split('/').pop()) : null; }, L = new Set();
    for (const m of g.materials || []) (function 走(o, 键) { for (const [k, v] of Object.entries(o || {})) { if (!v || typeof v !== 'object') continue; if (/Texture$/.test(k) && v.index !== undefined) { const n = 名(v.index); if (!n) continue; L.add(n); if (!里) 记(n, '别0').外.add(p.id); else if (k === 'baseColorTexture' && 键 === 'pbrMetallicRoughness') { const q = 记(n, '底'); const c = JSON.stringify([g.textures[v.index].sampler ?? -1, v.texCoord || 0, v.extensions?.KHR_texture_transform || 0]); if ((采.get(n) ?? c) !== c) 动.add(n); /* 同一个包里一张图几种摆法：合并时会叠成一摞，补清时换不动，不砍 */ 采.set(n, c); } else { 记(n, '别'); } } else 走(v, k); } })(m, '');
    if (p.kind === 'shell' || p.kind === 'furn') 屋.add(p.id); if (屋.has(p.id)) 包[p.id] = [p.gz_bytes?.[档] || p.bytes?.[档] || 0, L];
  }
  const 表 = [], 号 = new Map(), 废 = [], 别 = [], 两截 = [], 大 = (n) => fs.statSync(path.join(root, 'data/tex', n)).size; let 小 = null;
  for (const [n, q] of [...图].sort((x, y) => (x[0] < y[0] ? -1 : 1))) {
    const f = path.join(root, 'data/tex', n); if (!fs.existsSync(f)) continue; if (!q.外.size && !q.底) { const u = new Uint8Array(fs.readFileSync(f)), t = 看图(u); if (!t) { 跳.add(n); 号.set(n, 表.length); 表.push([n, u.length]); /* 小色卡：几百字节，也写进表里，跟这间的墙一起先要 */ continue; } 废.push(n); let k = 0; for (let i = 1; i < t.层 && t.宽 % (4 << i) === 0 && t.高 % (4 << i) === 0; i++) k = i; if (t.压 === 1 && u.length < 9000) { const s = k ? 砍(u, k) : u; if (!小 || s.length < 小.length) 小 = s; } continue; }
    if (!q.底) { if (q.别) 别.push([n, [...q.外]]); if ([...q.外].some((id) => 屋.has(id))) { 号.set(n, 表.length); 表.push([n, 大(n)]); } /* 有活物的那间（宠物房）：不砍，只是跟着这间先要 */ continue; } const u = new Uint8Array(fs.readFileSync(f)), t = 看图(u), [k, 前] = !t || q.别 || 动.has(n) ? [0, 0] : 几层(t, u.length); if (!t) 跳.add(n); 号.set(n, 表.length); if (k) 两截.push([f, u, 前]); 表.push(k ? [n, u.length, 前, k, ...(q.外.size ? [[...q.外]] : [])] : [n, u.length]);
  }
  const 出包 = {}; for (const [id, [z, L]] of Object.entries(包)) 出包[id] = [z, ...[...L].map((n) => 号.get(n)).filter((i) => i !== undefined).sort((x, y) => (表[x][2] || 表[x][1]) - (表[y][2] || 表[y][1]))];
  const 光 = {}; for (const l of sc.lightmaps || []) for (const f of [l.files?.[档], l.lamp?.files?.[档]]) if (f) (光[l.room] ||= []).push([f.split('/').pop(), fs.existsSync(path.join(root, f)) ? fs.statSync(path.join(root, f)).size : 0]);
  const [先光, 省光] = 档 === 'd' && 粗光 ? 光先(root, sc) : [undefined, 0]; const s = JSON.stringify({ 版: 1, 图: 表, 包: 出包, 光, 废: 小 ? 废 : [], 别: 小 ? 别 : [], 假: 小 ? Buffer.from(小).toString('base64') : '', 光先: 先光 }), o = path.join(root, `data/哪间.${档}.json`);
  if (核) { const 有 = fs.existsSync(o) && fs.readFileSync(o, 'utf8') === s && 两截.every(([f, u, n]) => [[0, 0, n], [1, n, u.length]].every(([i, a, b]) => fs.existsSync(`${f}.${i}.seg`) && Buffer.compare(fs.readFileSync(`${f}.${i}.seg`), Buffer.from(u.subarray(a, b))) === 0)); if (!有) { bad++; console.error(`✗ 哪间.${档}.json 和现在的包对不上：要重出`); } continue; }
  fs.writeFileSync(o, s); for (const [f, u, n] of 两截) { fs.writeFileSync(`${f}.0.seg`, u.subarray(0, n)); fs.writeFileSync(`${f}.1.seg`, u.subarray(n)); } const 砍的 = 表.filter((q) => q[3]); console.log(`${档}：${Object.keys(出包).length} 个包、${表.length} 张底图、${砍的.length} 张先糊后清（先下 ${Math.round(砍的.reduce((n, q) => n + q[2], 0) / 1000)} KB，后补 ${Math.round(砍的.reduce((n, q) => n + q[1] - q[2], 0) / 1000)} KB）、${废.length} 张屋里用不上（${Math.round(废.reduce((n, q) => n + 大(q), 0) / 1000)} KB），假图 ${小?.length || 0} 字节，表 ${Math.round(s.length / 1000)} KB${先光 ? `；光照图先粗后细 ${Object.keys(先光).length} 张，开头少下 ${(省光 / 1e6).toFixed(1)} MB` : ''}`);
}
if (跳.size) console.log(`跳过 ${跳.size} 张看不懂的图（最多 ${最多跳}）：${[...跳].sort().join('、')}`); if (跳.size > 最多跳) { console.error(`✗ 看不懂的图有 ${跳.size} 张，超过 ${最多跳} 张，停：先查是不是丢了图`); process.exit(1); }
bad += 招呼(root, 核); // 网页一到就先要哪几件、小总表
if (核) console.log(bad ? `不对的 ${bad}` : '哪间表对得上'); process.exit(bad ? 1 : 0);

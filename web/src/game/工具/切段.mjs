// 上线前最后一步：把大件切成一段一段（每段 64 KB，已经压好）。下到一半断了，只补缺的那几段。包本身一个字不变，原件也留着。
//   node 切段.mjs <网页根，里头有 data/ 和 assets/> [--出 <夹子>，默认就放在原件旁边] [--档 m|d]
//   node 切段.mjs <网页根> --核    只核不切：段数对不对、拼回来和原件一不一样、现在用的包有没有漏切。换了模型忘了重切，这里会报
// 出：<原件名>.0.seg、.1.seg……和 data/段表.json。文件名里带着原件的哈希，服务器可以存一年。最后拼回来逐个对 sha，不对退 1。
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib'; import crypto from 'node:crypto';
const a = process.argv.slice(2), opt = (k) => { const i = a.indexOf(k); return i < 0 ? null : a.splice(i, 2)[1]; }, out0 = opt('--出'), 档 = opt('--档'), 只核 = a.includes('--核') && !!a.splice(a.indexOf('--核'), 1), root = a[0], N = 64000, sha = (b) => crypto.createHash('sha256').update(b).digest('hex'); if (!root) { console.error('用法：node 切段.mjs <网页根> [--出 夹子] [--档 m|d]'); process.exit(2); }
const out = out0 || root, 件 = {}; let n = 0, bytes = 0, bad = 0;
if (只核) {
  if (!fs.existsSync(path.join(out, 'data/段表.json'))) { console.error('✗ 这个网页根还没切过段：先跑不带 --核 的那条'); process.exit(1); }
  const T = JSON.parse(fs.readFileSync(path.join(out, 'data/段表.json'))), sc = JSON.parse(fs.readFileSync(path.join(root, 'data/scene.json'))), no = (t) => { bad++; console.error('✗', t); };
  for (const [f, [a0, z0, k]] of Object.entries(T.件)) { const o = path.join(root, f); if (!fs.existsSync(o)) { console.log('  旧的，页面已不用：', f); continue; } const P = []; for (let i = 0; i < k; i++) { const p = path.join(out, `${f}.${i}.seg`); if (!fs.existsSync(p)) { no(`少一段 ${f}.${i}.seg`); break; } P.push(fs.readFileSync(p)); } if (P.length < k) continue; const z = Buffer.concat(P); n += k; if (z.length !== z0) no(`${f} 段合起来 ${z.length}，该 ${z0}`); else { const b = zlib.gunzipSync(z); if (b.length !== a0 || sha(b) !== sha(fs.readFileSync(o))) no(`${f} 拼回来和原件不一样`); } }
  for (const p of sc.packages || []) for (const [d, f] of Object.entries(p.files || {})) { if (!/\.glb$/.test(f) || /\/col_/.test(f) || (档 && d !== 档) || T.件[f] || !fs.existsSync(path.join(root, f))) continue; if (zlib.gzipSync(fs.readFileSync(path.join(root, f)), { level: 9 }).length >= N * 1.5) no(`漏切 ${f}：换过模型，要重切`); }
  const A = path.join(root, 'assets'); for (const f of fs.existsSync(A) ? fs.readdirSync(A) : []) { if (!/\.(glb|bin)$/.test(f) || /^col_/.test(f) || T.件[`assets/${f}`]) continue; if (zlib.gzipSync(fs.readFileSync(path.join(A, f)), { level: 9 }).length >= N * 1.5) no(`漏切 assets/${f}：换过人、动作或地，要重切`); }
  console.log(`核了 ${Object.keys(T.件).length} 件、${n} 段，不对的 ${bad}`); process.exit(bad ? 1 : 0);
}
for (const d of ['data/models', 'assets']) { const D = path.join(root, d); if (!fs.existsSync(D)) continue; for (const f of fs.readdirSync(D).sort()) {
  if (!/\.(glb|bin)$/.test(f) || /^col_/.test(f) || (档 && d === 'data/models' && !f.includes(`.${档}.`))) continue; const b = fs.readFileSync(path.join(D, f)), z = zlib.gzipSync(b, { level: 9 }); if (z.length < N * 1.5) continue; const k = Math.ceil(z.length / N), P = []; fs.mkdirSync(path.join(out, d), { recursive: true });
  for (let i = 0; i < k; i++) { const s = z.subarray(i * N, (i + 1) * N), p = path.join(out, d, `${f}.${i}.seg`); fs.writeFileSync(p, s); P.push(fs.readFileSync(p)); n++; bytes += s.length; } if (sha(zlib.gunzipSync(Buffer.concat(P))) !== sha(b)) { bad++; console.error('拼回来不对', f); } 件[`${d}/${f}`] = [b.length, z.length, k];
} }
fs.mkdirSync(path.join(out, 'data'), { recursive: true }); let 先 = {}; try { const p = JSON.parse(fs.readFileSync(path.join(root, 'data/scene.json'))).packages.find((x) => x.id === 'first'); 先 = p.files; } catch { /* 没有总表就不记 */ } /* 全园简样叫什么：手机不用等总表就能先下 */ fs.writeFileSync(path.join(out, 'data/段表.json'), JSON.stringify({ 段: N, 先, 件 })); console.log(`${Object.keys(件).length} 件切成 ${n} 段，合 ${(bytes / 1e6).toFixed(1)} MB，段表 ${(fs.statSync(path.join(out, 'data/段表.json')).size / 1000).toFixed(1)} KB，不对的 ${bad}`); if (bad) process.exit(1);

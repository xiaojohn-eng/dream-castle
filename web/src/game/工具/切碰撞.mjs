// 把 world-col.bin 切成一片一片：先下脚底下的，别的走近再下。每一片还是 world-col.bin 那个格式，碰撞.js 直接能读。
//   node 切碰撞.mjs <world-col.bin> <出到哪个夹子>
// 出：片-<名>.bin 若干（里头已经压好）、片表.json（每片管哪一块地方、多大）。最后自己核一遍：每个三角、每根柱子都至少在一片里，不对就退 1。
import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto'; import zlib from 'node:zlib';
const [src, out] = process.argv.slice(2); if (!src || !out) { console.error('用法：node 切碰撞.mjs <bin> <夹子>'); process.exit(2); }
const nb = fs.readFileSync(src), buf = nb.buffer.slice(nb.byteOffset, nb.byteOffset + nb.length), h = new Uint32Array(buf, 0, 8); if (h[0] !== 0x31434747) { console.error('不是碰撞文件'); process.exit(1); }
let o = 32; const T = []; for (let c = 0; c < 3; c++) { const nv = h[1 + c * 2], ni = h[2 + c * 2], P = new Int16Array(buf, o, nv * 3); o += Math.ceil((nv * 3) / 2) * 4; const I = new Uint32Array(buf, o, ni); o += ni * 4; T.push({ P, I }); }
const W = new Int16Array(buf, o), cyl = []; for (let i = 0, k = 0; i < h[7]; i++) { const n = (W[k] & 0xffff) >> 8, L = 3 + n * 2, q = W.slice(k, k + L), b = [1e9, -1e9, q[1] / 200, q[2] / 200, 1e9, -1e9]; for (let j = 0; j < n; j++) { const x = q[3 + j * 2] / 200, z = q[4 + j * 2] / 200; b[0] = Math.min(b[0], x); b[1] = Math.max(b[1], x); b[4] = Math.min(b[4], z); b[5] = Math.max(b[5], z); } cyl.push({ q, b }); k += L; }
// 地方怎么分：[名, x0, x1, z0, z1, y0, y1]（three 坐标，米）。城堡按楼层分三层，每层东中西三片；外面分大块。改模型不用改这里，搬了城堡才要
const F = 1e3, R = [['落地', -22, 22, 34, 84, -F, F], ['门前', -22, 22, 3, 34, -F, F], ['南墙', -22, 22, 84, 140, -F, F]];
for (const [n, y0, y1] of [['一楼', -F, 4.7], ['二楼', 4.7, 10.1], ['屋顶', 10.1, F]]) for (const [m, a, b] of [['西', -33, -11], ['中', -11, 11], ['东', 11, 33]]) R.push([n + m, a, b, -40, 3, y0, y1]);
for (const [s, a, b] of [['西', -78, -33], ['东', 33, 78]]) R.push([`${s}院`, a, b, -40, 3, -F, F]);
for (const [s, a, b] of [['西', -78, -22], ['东', 22, 78]]) R.push([`${s}南近`, a, b, 3, 44, -F, F], [`${s}南远`, a, b, 44, 140, -F, F]);
for (const [s, a, b] of [['远西', -140, -78], ['远东', 78, 140]]) R.push([`${s}南`, a, b, 3, 140, -F, F], [`${s}北`, a, b, -40, 3, -F, F]);
for (const [s, a, b] of [['北西', -140, -78], ['北中西', -78, -33], ['北中', -33, 33], ['北东', 33, 140]]) for (const [m, c, d] of [['近', -78, -40], ['远', -150, -78]]) R.push([s + m, a, b, c, d, -F, F]);
const M = 0.75; // 边上多带一圈：人有 0.3 米粗，站在边上也要碰得着隔壁的墙
fs.mkdirSync(out, { recursive: true });
const seen = T.map((t) => new Uint8Array(t.I.length / 3)), seenC = new Uint8Array(cyl.length), list = []; let sumGz = 0;
for (const [name, x0, x1, z0, z1, y0, y1] of R) {
  const hit = (b) => b[1] >= x0 - M && b[0] <= x1 + M && b[5] >= z0 - M && b[4] <= z1 + M && b[3] >= y0 - M && b[2] <= y1 + M, parts = [], head = new Uint32Array(8); head[0] = 0x31434747; let nt = 0;
  for (let c = 0; c < 3; c++) {
    const { P, I } = T[c], map = new Map(), p = [], ix = [];
    for (let i = 0; i < I.length; i += 3) {
      const b = [1e9, -1e9, 1e9, -1e9, 1e9, -1e9]; for (let j = 0; j < 3; j++) for (let k = 0; k < 3; k++) { const v = P[I[i + j] * 3 + k] / 200; if (v < b[k * 2]) b[k * 2] = v; if (v > b[k * 2 + 1]) b[k * 2 + 1] = v; }
      if (!hit(b)) continue; seen[c][i / 3] = 1; nt++; for (let j = 0; j < 3; j++) { const v = I[i + j]; let n = map.get(v); if (n === undefined) { map.set(v, (n = map.size)); p.push(P[v * 3], P[v * 3 + 1], P[v * 3 + 2]); } ix.push(n); }
    }
    head[1 + c * 2] = map.size; head[2 + c * 2] = ix.length; const pb = Buffer.alloc(Math.ceil(p.length / 2) * 4); for (let i = 0; i < p.length; i++) pb.writeInt16LE(p[i], i * 2); parts.push(pb, Buffer.from(new Uint32Array(ix).buffer));
  }
  let nc = 0; cyl.forEach((q, i) => { if (hit(q.b)) { nc++; seenC[i] = 1; parts.push(Buffer.from(q.q.buffer, q.q.byteOffset, q.q.byteLength)); } }); head[7] = nc; if (!nt && !nc) continue;
  let B = Buffer.concat([Buffer.from(head.buffer), ...parts]); if (B.length % 4) B = Buffer.concat([B, Buffer.alloc(4 - (B.length % 4))]);
  const z = zlib.gzipSync(B, { level: 9 }); fs.writeFileSync(path.join(out, `片-${name}.bin`), z); sumGz += z.length; // 存的就是压好的：服务器不给 .bin 开压缩也不怕
  list.push({ id: name, box: [x0, x1, z0, z1], y: [Math.max(y0, -50), Math.min(y1, 90)], 三角: nt, 柱: nc, 压: z.length, 原: B.length }); console.log(name.padEnd(6), String(nt).padStart(6), '三角', String(nc).padStart(5), '柱', (z.length / 1000).toFixed(0).padStart(5), 'KB');
}
const lost = seen.map((s) => s.reduce((a, v) => a + !v, 0)), lostC = seenC.reduce((a, v) => a + !v, 0), old = fs.readdirSync(out).filter((f) => /^片-.*\.bin$/.test(f) && !list.some((q) => f === `片-${q.id}.bin`));
fs.writeFileSync(path.join(out, '片表.json'), JSON.stringify({ 说明: '碰撞切成一片一片，由 工具/切碰撞.mjs 切。box 是 [x0,x1,z0,z1]，y 是 [低,高]，three 坐标', sha: crypto.createHash('sha256').update(nb).digest('hex').slice(0, 8), 片: list }));
console.log(`${list.length} 片，合 ${(sumGz / 1000).toFixed(0)} KB（整个压好 ${(zlib.gzipSync(nb, { level: 9 }).length / 1000).toFixed(0)} KB），漏的三角 ${lost.join('/')}，漏的柱 ${lostC}${old.length ? `；夹子里有不用的旧片，请自己拿走：${old}` : ''}`); if (lost.some(Boolean) || lostC) process.exit(1);

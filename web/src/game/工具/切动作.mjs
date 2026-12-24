// 动作拆两包：先（站、走、跑、跳、落地、坐……）、后（别的）。转的数存成 16 位（差不到万分之一），小一半多。身材表也拆：先用的一张小表，每个人的腿和手臂各一份。
//   node 切动作.mjs <motions.glb> <motions.json> <出到哪个夹子>
// 出：动作-先.glb、动作-后.glb、人物表.json、身材-<人>.json。最后读回来逐个数比，差太多就退 1。
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib';
const [src, js, out] = process.argv.slice(2), 先 = ['idle', 'walk', 'run', 'jump_start', 'fall', 'land', 'sit', 'roll', 'dive', 'getup']; if (!out) { console.error('用法：node 切动作.mjs <glb> <json> <夹子>'); process.exit(2); }
const N = { SCALAR: 1, VEC3: 3, VEC4: 4 }, gz = (b) => (zlib.gzipSync(b, { level: 9 }).length / 1000).toFixed(0), kb = (b) => (b.length / 1000).toFixed(0);
const read = (b) => {
  const n = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n);
  const get = (i) => { const a = j.accessors[i], v = j.bufferViews[a.bufferView], k = N[a.type], f = a.componentType === 5126, at = (v.byteOffset || 0) + (a.byteOffset || 0), c = a.count * k, r = new Float64Array(c); if (v.byteStride && v.byteStride !== k * (f ? 4 : 2)) throw new Error('隔着放的，不认'); for (let q = 0; q < c; q++) r[q] = f ? bin.readFloatLE(at + q * 4) : Math.max(-1, bin.readInt16LE(at + q * 2) / 32767); return r; };
  return { j, get };
};
const S = read(fs.readFileSync(src)), miss = 先.filter((n) => !S.j.animations.some((a) => a.name === n)); if (miss.length) { console.error('缺动作', miss); process.exit(1); }
function write(keep) {
  const acc = [], views = [], bufs = [], same = new Map(); let at = 0;
  const put = (arr, type, ct, extra) => {
    const b = ct === 5126 ? Buffer.from(Float32Array.from(arr).buffer) : Buffer.from(Int16Array.from(arr, (x) => Math.round(Math.max(-1, Math.min(1, x)) * 32767)).buffer), key = `${type}${ct}${b.toString('latin1')}`; if (same.has(key)) return same.get(key);
    const pad = (4 - (b.length % 4)) % 4; views.push({ buffer: 0, byteOffset: at, byteLength: b.length }); bufs.push(b, Buffer.alloc(pad)); at += b.length + pad;
    acc.push({ bufferView: views.length - 1, componentType: ct, count: arr.length / N[type], type, ...(ct === 5122 ? { normalized: true } : {}), ...extra }); same.set(key, acc.length - 1); return acc.length - 1;
  };
  const animations = S.j.animations.filter((a) => keep(a.name)).map((a) => ({ name: a.name, channels: a.channels, samplers: a.samplers.map((s) => { const t = S.get(s.input), four = S.j.accessors[s.output].type === 'VEC4'; return { input: put(t, 'SCALAR', 5126, { min: [t[0]], max: [t[t.length - 1]] }), output: put(S.get(s.output), four ? 'VEC4' : 'VEC3', four ? 5122 : 5126), ...(s.interpolation && s.interpolation !== 'LINEAR' ? { interpolation: s.interpolation } : {}) }; }) }));
  const j = { asset: S.j.asset, scene: S.j.scene, scenes: S.j.scenes, nodes: S.j.nodes.map((n) => { const q = { ...n }; delete q.mesh; delete q.skin; return q; }), animations, accessors: acc, bufferViews: views, buffers: [{ byteLength: at }] };
  let J = Buffer.from(JSON.stringify(j)); J = Buffer.concat([J, Buffer.alloc((4 - (J.length % 4)) % 4, 32)]); const B = Buffer.concat(bufs), hd = Buffer.alloc(20), h2 = Buffer.alloc(8);
  hd.writeUInt32LE(0x46546c67, 0); hd.writeUInt32LE(2, 4); hd.writeUInt32LE(28 + J.length + B.length, 8); hd.writeUInt32LE(J.length, 12); hd.writeUInt32LE(0x4e4f534a, 16); h2.writeUInt32LE(B.length, 0); h2.writeUInt32LE(0x004e4942, 4); return Buffer.concat([hd, J, h2, B]);
}
fs.mkdirSync(out, { recursive: true }); let bad = 0, n = 0;
for (const [f, keep] of [['动作-先', (x) => 先.includes(x)], ['动作-后', (x) => !先.includes(x)]]) {
  const b = write(keep), D = read(b); fs.writeFileSync(path.join(out, `${f}.glb`), b); let worst = 0;
  for (const a of D.j.animations) { n++; const q = S.j.animations.find((x) => x.name === a.name); if (JSON.stringify(q.channels) !== JSON.stringify(a.channels)) bad++; a.samplers.forEach((s, i) => { for (const k of ['input', 'output']) { const x = S.get(q.samplers[i][k]), y = D.get(s[k]); if (x.length !== y.length) { bad++; return; } for (let u = 0; u < x.length; u++) worst = Math.max(worst, Math.abs(x[u] - y[u])); } }); }
  if (worst > 1e-4) bad++; console.log(f, D.j.animations.length, '个', kb(b), 'KB，压', gz(b), 'KB，最大差', worst.toExponential(1));
}
if (n !== S.j.animations.length) { console.error('动作个数不对', n); bad++; }
const I = JSON.parse(fs.readFileSync(js, 'utf8')), id = Object.fromEntries(Object.values(I.people).map((p) => [p.rig, p.id])), slim = { ...I, rigs: {} };
for (const [k, r] of Object.entries(I.rigs)) { const rest = { ...r }; rest.own = {}; rest.legs = {}; /* 空的也要在：换身材.js 直接按名字取，没有就报错 */ slim.rigs[k] = rest; const s = JSON.stringify({ rig: k, own: r.own || {}, ...(r.legs ? { legs: r.legs } : {}) }); fs.writeFileSync(path.join(out, `身材-${id[k] || k}.json`), s); console.log(`身材-${id[k] || k}.json`, kb(s), 'KB，压', gz(s)); }
const s = JSON.stringify(slim); fs.writeFileSync(path.join(out, '人物表.json'), s); console.log('人物表.json', kb(s), 'KB，压', gz(s)); if (bad) { console.error('不对', bad); process.exit(1); }

// 核压完的包：每个部件的底色和做件人交的原件是不是同一张图。只读。
// 用法：node 核底色.mjs <报告.json> <原件夹 blender/out> <块,块> <压完.glb> ...     文件名带 .m. 的和「-手机」原件比
// 两边都缩到 16×16、乘上底色系数再比：图差 = 平均差（0–255）；转了纯色的只比平均色。图差 > 12 或色差 > 12 算「差得大」，退出 1。
// 改：只比看得见的部分（镂空料按它自己的透明界线，半透明料按透明度加权）；另记两样只提醒、不拦：露多少（不透明的占比）差 > 0.06；边长缩到四分之一以下。界线没动。
// 环境变量 YAFA=3：第三版压法不给草调色，草坪直接和原件比。
import fs from 'node:fs';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';
sharp.concurrency(1);
const [rep, src, blocks, ...pkgs] = process.argv.slice(2);
const here = path.dirname(new URL(import.meta.url).pathname);
const B = process.env.BASIS || decodeURIComponent(path.join(here, '../../../web/node_modules/three/examples/jsm/libs/basis/'));
const mod = { exports: {} };
new Function('module', 'exports', '__dirname', '__filename', 'require', fs.readFileSync(`${B}basis_transcoder.js`, 'utf8'))(mod, mod.exports, B, `${B}basis_transcoder.js`, (n) => ({ fs, path }[n.replace('node:', '')]));
const basis = await mod.exports({ wasmBinary: fs.readFileSync(`${B}basis_transcoder.wasm`) }); basis.initializeBasis();
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const N = 16; const s2l = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4); const l2s = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);
const cache = new Map(), kept = new Map();
async function pix(t, cut, src) { // 贴图 → 16×16 的 RGBA；cut：镂空料的透明界线（0–255），半透明料给 0，不透明料给 -1
  if (!t || !t.getImage()) return null;
  const C = src ? kept : cache, c0 = C.get(t) || new Map(); C.set(t, c0); if (c0.has(cut)) return c0.get(cut);
  let d, w, h;
  if (t.getMimeType() === 'image/ktx2') {
    const f = new basis.KTX2File(t.getImage()); if (!f.isValid() || !f.startTranscoding()) throw new Error(`解不开 ${t.getName()}`);
    w = f.getWidth(); h = f.getHeight(); d = new Uint8Array(f.getImageTranscodedSizeInBytes(0, 0, 0, 13)); // 一律用最大那层比：缩小层是按亮度另算的，高反差图会误报
    if (!f.transcodeImage(d, 0, 0, 0, 13, 0, -1, -1)) throw new Error('转不出来'); f.close(); f.delete();
  } else { const q = await sharp(t.getImage()).ensureAlpha().raw().toBuffer({ resolveWithObject: true }); d = q.data; w = q.info.width; h = q.info.height; }
  const acc = new Float64Array(N * N * 5), W = Math.max(w, N), H = Math.max(h, N);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = (Math.floor(y * h / H) * w + Math.floor(x * w / W)) * 4, o = (Math.floor(y * N / H) * N + Math.floor(x * N / W)) * 5;
    const a = cut < 0 ? 1 : cut > 0 ? (d[i + 3] >= cut ? 1 : 0) : d[i + 3] / 255;
    for (let k = 0; k < 3; k++) acc[o + k] += d[i + k] * a; acc[o + 3] += a; acc[o + 4]++;
  }
  const r = { px: Math.max(w, h), d: Buffer.alloc(N * N * 4), a: new Float64Array(N * N) };
  for (let i = 0; i < N * N; i++) { const o = i * 5, a = acc[o + 3]; for (let k = 0; k < 3; k++) r.d[i * 4 + k] = a ? Math.round(acc[o + k] / a) : 0; r.a[i] = a / acc[o + 4]; }
  c0.set(cut, r); return r;
}
// 换料表的「H24_草坪」是有意给草调色（compress_glb2.mjs 的 grassAdjust）：原件先照同样的数调好再比，界线不放宽
const H24 = JSON.parse(fs.readFileSync(decodeURIComponent(path.join(here, '../../../渲染/材质替换表.json')), 'utf8')).rules.find((r) => r.id === 'H24_草坪');
const isGrass = (m) => (H24.match.material_name_contains || []).some((s) => m.getName().includes(s)) || (H24.match.texture_contains || []).some((s) => [m.getBaseColorTexture(), m.getNormalTexture(), m.getMetallicRoughnessTexture()].some((t) => t && `${t.getName()} ${t.getURI()}`.includes(s)));
async function grass(p) {
  const w = H24.web, dry = w['枯黄混色'].颜色, mix = Math.min(0.12, w['枯黄混色'].最多); const rgb = Buffer.alloc(N * N * 3); for (let i = 0; i < N * N; i++) p.d.copy(rgb, i * 3, i * 4, i * 4 + 3);
  const q = await sharp(rgb, { raw: { width: N, height: N, channels: 3 } }).modulate({ saturation: w['饱和度'] }).raw().toBuffer(); const d = Buffer.from(p.d);
  for (let i = 0; i < N * N; i++) for (let k = 0; k < 3; k++) d[i * 4 + k] = Math.round(q[i * 3 + k] * (1 - mix) + dry[k] * 255 * mix);
  return { px: p.px, d, a: p.a };
}
const OTHER = 'SHELL_A SHELL_B SITE_A SITE_B SITE_C ZOO ROOF RAIN F2L F2RA F2RB ATR F1A F1B F1C FTN KID PLAY'.split(' ').filter((b) => !blocks.split(',').includes(b)); // 没换的块：件名带块名，不拿重名的料比
async function look(m, src) { // 乘上系数后的 16×16，加看得见部分的平均色、露多少
  const mode = m.getAlphaMode(), cut = mode === 'MASK' ? Math.max(1, m.getAlphaCutoff() * 255) : mode === 'BLEND' ? 0 : -1;
  let p = await pix(m.getBaseColorTexture(), cut, src); if (p && src && process.env.YAFA !== '3' && isGrass(m)) p = await grass(p); const f = m.getBaseColorFactor(); const o = [], mean = [0, 0, 0]; let wsum = 0;
  for (let i = 0; i < N * N; i++) { const a = p ? p.a[i] : 1; wsum += a; for (let k = 0; k < 3; k++) { const v = Math.min(1, (p ? s2l(p.d[i * 4 + k] / 255) : 1) * f[k]); mean[k] += v * a; o.push(l2s(v) * 255); } }
  const show = wsum / (N * N) * (mode === 'BLEND' ? f[3] : 1);
  return { tex: !!p, px: p?.px || 0, o, mean: mean.map((v) => l2s(v / Math.max(wsum, 1e-9)) * 255), a: p ? p.a : null, show };
}
// 原件每档只读一遍（原来每个包都重读 11 块，378 个包要五分半）。名字会重（material、plant01、石板铺地 好几块都有，图却不同）：
// 都记下来，件名带块名的只和自己那块比；看不出是哪块的，和同名的逐个比，取最像的那个
const REF = {};
async function refs(mob) {
  if (REF[mob]) return REF[mob]; for (const k of Object.keys(REF)) delete REF[k];
  const ref = new Map(), byMat = new Map(), add = (m, k, v) => (m.get(k) || m.set(k, []).get(k)).push(v);
  for (const b of blocks.split(',')) { const rt = (await io.read(path.join(src, `${b}${mob ? '-手机' : ''}.glb`))).getRoot(); for (const m of rt.listMaterials()) add(byMat, m.getName(), { b, m }); for (const n of rt.listNodes()) if (n.getMesh()) add(ref, n.getName(), { b, m: n.getMesh().listPrimitives().map((p) => p.getMaterial()) }); }
  return (REF[mob] = { ref, byMat });
}
const mine = (L, name) => { if (!L) return []; const q = L.filter((x) => name.replace(/^构件_/, '').startsWith(`${x.b}_`)); return q.length ? q : L; };
// 换料表 室内的石板地面有意换成灰白石砖。包里已是石砖图的，拿石砖原图来比，照样要像
const H21 = JSON.parse(fs.readFileSync(decodeURIComponent(path.join(here, '../../../渲染/材质替换表.json')), 'utf8')).rules.find((r) => r.id === 'H21_室内石砖');
const TILE = [...new Set(Object.values(H21.web['换贴图']))].find((f) => /_color\.jpg$/.test(f)); let tile = null;
function tiled(a, y) { // 原料、包里的料 → 石砖原图做的「原料」；不是这条就给空
  if (!H21.match.material_name_contains.some((k) => a.getName().includes(k)) || path.basename(TILE, '.jpg') !== (y.getBaseColorTexture()?.getName() || '').replace(/\.(jpg|webp|ktx2)$/, '')) return null;
  const f = decodeURIComponent(path.join(here, '../../../', TILE)); if (!fs.existsSync(f)) return null;
  tile ||= { getImage: () => fs.readFileSync(f), getMimeType: () => 'image/jpeg', getName: () => TILE };
  return { getName: () => a.getName(), getAlphaMode: () => 'OPAQUE', getAlphaCutoff: () => 0, getBaseColorTexture: () => tile, getBaseColorFactor: () => [1, 1, 1, 1], getNormalTexture: () => null, getMetallicRoughnessTexture: () => null };
}
const out = []; let bad = 0;
for (const pk of pkgs) {
  const mob = /\.m\.glb$/.test(pk); const { ref, byMat } = await refs(mob);
  const doc = await io.read(pk); const seen = new Map(); let noref = 0, others = 0; const lost = [];
  for (const n of doc.getRoot().listNodes()) {
    const nm = n.getName() || n.getParentNode()?.getName() || ''; if (!n.getMesh()) continue; if (OTHER.some((b) => nm.startsWith(`${b}_`))) { others++; continue; }
    const ps = n.getMesh().listPrimitives(), r = mine(ref.get(nm), nm).filter((x) => x.m.length === ps.length), who = nm.replace(/^构件_/, '').split('_')[0];
    if (!r.length) { // 合包时并起来的大件：按料名和原件比
      const q = ps.map((p) => mine(byMat.get(p.getMaterial()?.getName()), nm).map((x) => x.m)); q.forEach((o, i) => { if (o.length) seen.set(`${who}|${o[0].getName()}|${o[0].getName()}`, [o, ps[i].getMaterial(), nm]); });
      if (q.every((o) => o.length)) continue;
      noref++; if (lost.length < 8) lost.push(nm); continue; }
    ps.forEach((p, i) => { const m = p.getMaterial(), o = r.map((x) => x.m[i]).filter(Boolean); if (m && o.length) seen.set(`${who}|${o[0].getName()}|${m.getName()}`, [o, m, nm]); });
  }
  const names = new Set([...seen.values()].map(([L]) => L[0].getName())); const row = { 包: path.basename(pk), 比了: seen.size, 对不上部件: noref, 料: [...names], 例: lost, 转纯色: [], 差得大: [] };
  for (const [L, b, node] of seen.values()) {
    const y = await look(b); let best = null;
    for (const a0 of new Set(L)) { const a = tiled(a0, b) || a0;
      const x = await look(a, true), hid = x.show < 0.001 && y.show < 0.001, dc = hid ? 0 : Math.max(...[0, 1, 2].map((k) => Math.abs(x.mean[k] - y.mean[k]))), ds = Math.abs(x.show - y.show);
      let d = null; if (x.tex && y.tex && !hid) { let s = 0, w = 0; x.o.forEach((v, i) => { const j = Math.floor(i / 3), q = Math.min(x.a[j], y.a[j]); s += Math.abs(v - y.o[i]) * q; w += q; }); d = s / Math.max(w, 1e-6); }
      const far = Math.max(dc, d ?? 0); if (!best || far < best.far) best = { a, x, hid, dc, ds, d, far };
    }
    const { a, x, hid, dc, ds, d } = best;
    const e = { 料: a.getName(), 部件: node, 图差: d === null ? null : +d.toFixed(1), 色差: +dc.toFixed(1), 露: `${x.show.toFixed(3)}→${y.show.toFixed(3)}`, 边长: `${x.px}→${y.px}` };
    if (x.tex && !y.tex) row.转纯色.push(e);
    if (!hid && (ds > 0.06 || (x.px >= 256 && y.px && y.px * 4 < x.px))) (row.提醒 ||= []).push(e);
    if (hid) (row.两边都看不见 ||= []).push(a.getName());
    if (dc > 12 || (d !== null && d > 12)) row.差得大.push(e);
  }
  bad += row.差得大.length; out.push(row);
  console.log(`${row.包} 比了 ${row.比了} 种料，差得大 ${row.差得大.length}，转纯色 ${row.转纯色.length}，对不上部件 ${noref} ${lost.join('、')}，别的块 ${others} 件没比`);
  for (const e of row.差得大) console.log(`   ${e.料} @${e.部件} 图差 ${e.图差} 色差 ${e.色差} 露 ${e.露} 边长 ${e.边长}`);
  for (const e of row.提醒 || []) console.log(`   〔提醒，看图定〕${e.料} @${e.部件} 图差 ${e.图差} 色差 ${e.色差} 露 ${e.露} 边长 ${e.边长}`);
  cache.clear();
}
fs.writeFileSync(rep, JSON.stringify(out, null, 1));
process.exit(bad ? 1 : 0);

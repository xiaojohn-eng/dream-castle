// 合装：首屏简化版 first（数据约定 v2 第二节：室外各块和外立面的简化版，合成一个包，打开三维就下）。
// 用法：nice -n 10 node 首屏.mjs
// 料：合装/导出/ 下 facade、out_s、out_w、out_n、out_nw 的手机档（.m.glb）。
// 简化：去掉世界包围盒最长边 <2 m 的件、实例 >20 份的撒点、带骨骼的动物、灯；网格 meshopt 减到约 30%；
//       大喷泉不减面（才三千多面，减了水面和石台对不上边、露白尖角），水柱水花不带；
//       低矮竖着的透明插片（花丛卡、篱枝、铁丝网、栏杆板，顶不过 3 米）不带：没了贴图就是一片灰黑方块；平铺的花地留着；
//       贴图缩到桌面档 512、手机档 256（格式不改，KTX2 归后一步）。
// 输出：合装/导出/first.d.glb、first.m.glb，统计 合装/导出/统计/first.<d|m>.json
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import sharp from 'sharp';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { mergeDocuments, unpartition, dedup, weld, prune, simplifyPrimitive } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';

const ROOT = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, ''));
const OUTD = path.join(ROOT, '合装/导出');
const SRC = ['facade', 'out_s', 'out_w', 'out_n', 'out_nw', 'out_ks', 'out_kn'].map(id => path.join(OUTD, `${id}.m.glb`)).filter((f, i) => i < 5 || fs.existsSync(f)); // 后两个是单独成包的新喷泉：烤地面影子要用
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
await MeshoptSimplifier.ready;
const FOUNTAIN = /^(FTN_喷泉|FTN_FOUNTAIN_BASIN|SITE_A_喷泉环路)/, JET = /水柱|水花|清水/;

// 一个图元在世界里从多高到多高
function yRange(n, p) {
  const W = n.getWorldMatrix(), a = p.getAttribute('POSITION').getMin([]), b = p.getAttribute('POSITION').getMax([]); let lo = Infinity, hi = -Infinity;
  for (const x of [a[0], b[0]]) for (const y of [a[1], b[1]]) for (const z of [a[2], b[2]]) { const h = W[1] * x + W[5] * y + W[9] * z + W[13]; lo = Math.min(lo, h); hi = Math.max(hi, h); }
  return [lo, hi];
}
const CAR = /^SITE_B_(停着的车|车库里的车|车_)/; // 汽车减不动（一辆四五千面），远处也看不清：不进首屏，等停车场那包来了再出
const card = (n, p) => { const m = p.getMaterial(); if (!m || m.getAlphaMode() === 'OPAQUE' || !m.getBaseColorTexture()) return false; const [lo, hi] = yRange(n, p); return hi - lo > 0.1 && hi < 3; };
function worldExtent(n) {
  const m = n.getMesh(); if (!m) return 0; const W = n.getWorldMatrix();
  let mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
  for (const p of m.listPrimitives()) {
    const A = p.getAttribute('POSITION'); if (!A) continue; const a = A.getMin([]), b = A.getMax([]);
    for (const x of [a[0], b[0]]) for (const y of [a[1], b[1]]) for (const z of [a[2], b[2]]) {
      const q = [W[0] * x + W[4] * y + W[8] * z + W[12], W[1] * x + W[5] * y + W[9] * z + W[13], W[2] * x + W[6] * y + W[10] * z + W[14]];
      for (let k = 0; k < 3; k++) { mn[k] = Math.min(mn[k], q[k]); mx[k] = Math.max(mx[k], q[k]); }
    }
  }
  return Math.max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]);
}

for (const [tier, px] of [['d', 512], ['m', 256]]) {
  const doc = await io.read(SRC[0]); const WALL = new Set(doc.getRoot().listNodes()); // 城堡外墙一件不去
  for (const f of SRC.slice(1)) mergeDocuments(doc, await io.read(f));
  const root = doc.getRoot(); const s0 = root.listScenes()[0];
  for (const s of root.listScenes().slice(1)) { for (const ch of s.listChildren()) s0.addChild(ch); s.dispose(); }
  root.setDefaultScene(s0); s0.setName('first');
  let drop = { 小件: 0, 撒点: 0, 骨骼: 0, 灯: 0, 水柱: 0, 插片: 0 };
  for (const n of root.listNodes()) {
    if (n.getExtension('KHR_lights_punctual')) { n.setExtension('KHR_lights_punctual', null); drop.灯++; }
    if (!n.getMesh()) continue;
    if (n.getSkin()) { n.setMesh(null); n.setSkin(null); drop.骨骼++; continue; }
    if (n.getMesh().listPrimitives().every(p => p.getMaterial() && JET.test(p.getMaterial().getName()))) { n.setMesh(null); n.setExtension('EXT_mesh_gpu_instancing', null); drop.水柱++; continue; }
    if (!n.getExtension('EXT_mesh_gpu_instancing') && n.getMesh().listPrimitives().some(p => card(n, p))) {   // 只摘插片那几面，同一个网格别处还要用就先复制
      const k = n.getMesh().listPrimitives().filter(p => !card(n, p)); drop.插片++;
      if (!k.length) { n.setMesh(null); continue; }
      const m = doc.createMesh(n.getMesh().getName()); for (const p of k) m.addPrimitive(p.clone()); n.setMesh(m);
    }
    const inst = n.getExtension('EXT_mesh_gpu_instancing');
    if (inst) { const s = inst.listSemantics()[0]; if (s && inst.getAttribute(s).getCount() > 20) { n.setMesh(null); n.setExtension('EXT_mesh_gpu_instancing', null); drop.撒点++; continue; } }
    if (CAR.test(n.getName())) { n.setMesh(null); n.setExtension('EXT_mesh_gpu_instancing', null); drop.汽车 = (drop.汽车 || 0) + 1; continue; }
    if (!inst && worldExtent(n) < 3.0) { n.setMesh(null); drop.小件++; }
  }
  for (const a of root.listAnimations()) a.dispose();
  for (const sk of root.listSkins()) sk.dispose();
  // 第二版：首屏不带贴图。每个材质的底色乘上它底色图的平均色，然后把所有贴图摘掉（第一版带 512/256 贴图，gzip 16.8 / 6.0 MB，超预算）
  const avg = new Map();
  for (const t of root.listTextures()) {
    try { const d = await sharp(Buffer.from(t.getImage())).resize(64, 64, { fit: 'fill' }).ensureAlpha().raw().toBuffer(); const c = [0, 0, 0]; let w = 0; for (let i = 0; i < d.length; i += 4) { const a = d[i + 3] / 255; w += a; for (let k = 0; k < 3; k++) c[k] += d[i + k] * a; } avg.set(t, c.map(v => (w ? v / w : 153) / 255)); } catch { avg.set(t, [0.6, 0.6, 0.6]); }
  }
  for (const m of root.listMaterials()) {
    const t = m.getBaseColorTexture(); const f = m.getBaseColorFactor();
    if (t && avg.has(t)) { const a = avg.get(t).map(v => Math.pow(v, 2.2)); m.setBaseColorFactor([f[0] * a[0], f[1] * a[1], f[2] * a[2], f[3]]); }
    m.setBaseColorTexture(null); m.setNormalTexture(null); m.setMetallicRoughnessTexture(null); m.setOcclusionTexture(null); m.setEmissiveTexture(null);
    for (const e of m.listExtensions()) m.setExtension(e.extensionName, null);
  }
  for (const n of root.listNodes()) { const m = n.getMesh(); if (m) for (const p of m.listPrimitives()) for (const s of p.listSemantics()) if (/^(TEXCOORD|TANGENT|COLOR)/.test(s)) p.setAttribute(s, null); }
  await doc.transform(
    prune({ keepLeaves: false }),
    unpartition(), dedup(), weld(),
  );
  const keep = new Set(root.listNodes().filter(n => n.getMesh() && FOUNTAIN.test(n.getName())).map(n => n.getMesh()));
  for (const m of root.listMeshes()) {                              // 同 functions 里的 simplify()，只是跳过喷泉
    if (keep.has(m)) continue;
    for (const p of m.listPrimitives()) {
      if (p.getMode() !== 4) continue;
      simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ratio: tier === 'd' ? 0.2 : 0.12, error: tier === 'd' ? 0.01 : 0.02 });
      if (!p.getIndices() || p.getIndices().getCount() === 0) p.dispose();
    }
    if (m.listPrimitives().length === 0) m.dispose();
  }
  await doc.transform(prune({ keepLeaves: false }));
  if (tier === 'm') {   // 手机首屏封顶：站在大门口、喷泉旁和开场俯看三处，看着最小又最费的远处件先不带，等那一包来了再出
    const TOP = +(process.env.FIRST_VERTS || 156000), EYES = [[0, 1.7, 104], [18, 2.2, 66], [82.5, 70, 125]], use = new Map(); let sum = 0;
    for (const n of root.listNodes()) {
      const m = n.getMesh(); if (!m) continue; const e = use.get(m) || { ns: [], s: 0, v: 0, fix: false }; use.set(m, e); e.ns.push(n);
      if (WALL.has(n) || FOUNTAIN.test(n.getName())) e.fix = true;
      if (e.ns.length === 1) { for (const p of m.listPrimitives()) e.v += p.getAttribute('POSITION').getCount(); sum += e.v; }
      const W = n.getWorldMatrix(), t = n.getExtension('EXT_mesh_gpu_instancing')?.getAttribute('TRANSLATION'), P = m.listPrimitives()[0].getAttribute('POSITION'), a = P.getMin([]), b = P.getMax([]), ext = worldExtent(n);
      for (let i = 0; i < (t ? t.getCount() : 1); i++) {
        const o = t ? t.getElement(i, []) : [0, 0, 0], q = [0, 1, 2].map((k) => (a[k] + b[k]) / 2 + o[k]), w = [0, 1, 2].map((k) => W[k] * q[0] + W[4 + k] * q[1] + W[8 + k] * q[2] + W[12 + k]);
        for (const E of EYES) e.s = Math.max(e.s, ext / Math.max(1, Math.hypot(w[0] - E[0], w[1] - E[1], w[2] - E[2])));
      }
    }
    for (const [m, e] of use) if (e.ns.every((n) => /_网页树/.test(n.getName()))) { sum -= e.v; use.delete(m); drop.后花园树 = (drop.后花园树 || 0) + 1; for (const n of e.ns) { n.setMesh(null); n.setExtension('EXT_mesh_gpu_instancing', null); } } // 没了贴图是灰片，又在城堡背后：连干带叶一起不带
    const L = [...use].filter(([, e]) => !e.fix && e.s < 0.045).sort((x, y) => x[1].s ** 2 / x[1].v - y[1].s ** 2 / y[1].v), out = [];
    for (const [m, e] of L) { if (sum <= TOP) break; sum -= e.v; out.push(`${e.ns[0].getName()} ${e.s.toFixed(3)} ${e.v}`); for (const n of e.ns) { n.setMesh(null); n.setExtension('EXT_mesh_gpu_instancing', null); } }
    drop.远处小件 = out.length; drop.远处小件名 = out; drop.剩顶点 = sum;
    await doc.transform(prune({ keepLeaves: false }));
  }
  root.getAsset().generator = '合装 首屏.mjs';
  let tris = 0;
  for (const n of root.listNodes()) {
    const m = n.getMesh(); if (!m) continue; const inst = n.getExtension('EXT_mesh_gpu_instancing'); let k = 1;
    if (inst) { const s = inst.listSemantics()[0]; k = s ? inst.getAttribute(s).getCount() : 1; }
    for (const p of m.listPrimitives()) tris += k * ((p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3);
  }
  const out = path.join(OUTD, `first.${tier}.glb`);
  await io.write(out + '.tmp.glb', doc); fs.renameSync(out + '.tmp.glb', out); fs.chmodSync(out, 0o644);
  const b = fs.readFileSync(out);
  const st = { 包: 'first', 档: tier, 料: SRC.map(f => path.basename(f)), 去掉: drop, 三角: Math.round(tris), 贴图边长: px, 贴图: root.listTextures().length,
    字节: b.length, gzip9字节: zlib.gzipSync(b, { level: 9 }).length, sha8: crypto.createHash('sha256').update(b).digest('hex').slice(0, 8) };
  fs.writeFileSync(path.join(OUTD, '统计', `first.${tier}.json`), JSON.stringify(st, null, 1));
  console.log(JSON.stringify(st));
}

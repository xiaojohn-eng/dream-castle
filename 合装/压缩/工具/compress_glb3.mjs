// 压缩管线 v3：贴图边长按「看得清」定，不按东西大小定。命令行和 compress_glb2.mjs 一样，可以直接换。
//   1. 每张贴图量「每米多少点」：边长 x √(贴图坐标面积 ÷ 真实面积)，按三角面积取中间值，缩放、实例、贴图变换都算进去；
//      手边眼前的东西每米 ≥ near 点，大墙大地面 ≥ far 点；取够用的最小边长，不放大。
//      图集（带透明的小花小叶）另保底：每朵、每片至少剩 60 点（手机 36）。
//   2. 省在别处：内容一样的贴图合一份（认图的内容，不认名字）；缩小了也看不出差别的再缩；纯色的换成颜色；看不出凹凸的法线、没变化的粗糙度去掉；
//      不透明材质的贴图去掉透明通道；没人读的坐标去掉；几何按固定格子取整（桌面最粗 0.5 mm）再压。
//   3. 每个材质的底色图压前压后各缩到 64x64 比一比，差得多就报错、不出包。
//      压前压后逐个比：节点名、extras、网格、三角数、位置、实例、动画、骨骼、灯、第二套贴图坐标、材质名。少一个退 1。
// 用法：node compress_glb3.mjs <输入.glb> <输出.glb> <desktop|mobile> [统计.json] [--block 块] [--subst 材质替换表.json]
//   [--kid 1024（孩子房底色图）] [--floorp 600（室内大片地面每米至少几点）] [--outp 300（室外大片平的每米至多几点）] [--ovr 料参数.json（只认 keepuv）]
//   [--near 450] [--far 300] [--card 1.78] [--obj 224] [--piece 60] [--q 质量] [--maxpx 2048] [--edges 全场边长.json] [--cache 贴图缓存夹] [--drop-tufts]
//   旧参数 --plan --outdoor --medpx --colorq --leafq --datapx --cap --animalcap --meshopt --small --med 收下但不用（新压法自己量）。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { NodeIO, Document, AnimationChannel, Node as GNode, Primitive } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRTextureBasisu, KHRMeshQuantization, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, prune, resample, weld, reorder, quantize } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import { encodeToKTX2 } from 'ktx2-encoder';
import sharp from 'sharp';

const argv = process.argv.slice(2);
const opt = (k) => { const i = argv.indexOf(k); if (i < 0) return undefined; const v = argv[i + 1]; argv.splice(i, 2); return v; };
const flag = (k) => { const i = argv.indexOf(k); if (i < 0) return false; argv.splice(i, 1); return true; };
const BLOCK = opt('--block') || '', SUBST = opt('--subst'), EDGES = opt('--edges'), CACHE = opt('--cache');
const DROP_TUFTS = flag('--drop-tufts');
flag('--outdoor'); for (const k of ['--plan', '--medpx', '--colorq', '--leafq', '--datapx', '--cap', '--animalcap', '--meshopt', '--small', '--med', '--simplify']) opt(k);
const o = { near: opt('--near'), far: opt('--far'), q: opt('--q'), maxpx: opt('--maxpx'), dk: opt('--datak'), rms: opt('--rms'), piece: opt('--piece'), card: opt('--card'), obj: opt('--obj'), kid: opt('--kid'), floorp: opt('--floorp'), outp: opt('--outp'), leafpx: opt('--leafpx'), flatpx: opt('--flatpx'), stepk: opt('--stepk') };
const OVR = opt('--ovr'), KEEPUV = new Set(OVR ? JSON.parse(fs.readFileSync(OVR, 'utf8')).keepuv || [] : []); // 上线那边的料参数：只认 keepuv（这几种料的贴图坐标不去），定边长的新压法自己量
const [inPath, outPath, tier = 'desktop', statPath] = argv; if (argv.length > 4) { console.error('不认得的参数：' + argv.slice(4).join(' ')); process.exit(2); }
if (!inPath || !outPath || !['desktop', 'mobile'].includes(tier)) { console.error('用法：node compress_glb3.mjs 输入.glb 输出.glb desktop|mobile [统计.json] [--block 块] [--subst 表.json] …（见文件头）'); process.exit(2); }
const MOB = tier === 'mobile';
// 每米多少点，手机减半。约定先定的 400 / 200 试拍下来不够：孩子离 0.9–1.2 米看，1080 屏上一米约占 800–950 点，雨林植物墙和小花比旧压法糊。
// 花叶给到 800（最抢眼），近处 450，大墙 300：再高看不出多少，18 块合计就超 45 / 16 MB 了
const NEAR = +(o.near ?? (MOB ? 225 : 450)), FAR = +(o.far ?? (MOB ? 150 : 300)), CARD = +(o.card ?? 1.78); // CARD：花卡、叶卡图集再乘这么多
const OBJ = +(o.obj ?? (MOB ? 112 : 224)), OBJMAX = MOB ? 800 : 1600; // 小东西（动物、摆件）会凑近看：最长边至少这么多点，但每米不超过 OBJMAX
const MAXPX = +(o.maxpx ?? (MOB ? 1024 : 2048));
const LEAFPX = +(o.leafpx ?? 0); // 花、叶、草这些带透明的图，边长最多这么多（0 = 不管）。包太大时单给一个包用
const FLATPX = +(o.flatpx ?? 0); // 反复铺的底色图（花毯、石板）边长最多这么多（0 = 不管）；图集和孩子房不算
const STEPK = +(o.stepk ?? 1);   // 几何格子放粗几倍（1 = 不放）：不减面，只是每个点的位置取整粗一点
const PIECE = +(o.piece ?? (MOB ? 36 : 60)); // 图集里每朵、每片至少剩几个点
const KIDPX = +(o.kid ?? (MOB ? 512 : 1024)); // 孩子房底色图的边长；凹凸、粗糙度是它的一半
const OUT = /^(SITE_|SHELL_|ZOO|PLAY|FTN|out_)/.test(BLOCK), FARB = /^(SITE_|SHELL_|out_)/.test(BLOCK), FLOORP = +(o.floorp ?? (MOB ? 300 : 600)), OUTP = +(o.outp ?? (MOB ? 150 : 300)) * (/^SHELL_/.test(BLOCK) ? 2 / 3 : 1), OLDPX = MOB ? 512 : 1024; // 室内大片地面至少每米几点；室外大片平的最多每米几点（城堡外墙再少三分之一，仍比上一版密一半）；往上加的那两条，加到上一版的边长 OLDPX 就停
const DATAK = +(o.dk ?? 0.3);            // 法线、粗糙度的点数是底色的几倍
const QC = +(o.q ?? (MOB ? 108 : 120)); // ETC1S 质量（1–255）：底色
const RMS = +(o.rms ?? 2);              // 缩一档后和不缩差多少（0–255 的均方根）算「看不出」
const BIG_M = 2.5;                      // 连成一片的面，第二长的边 ≥ 这个数（米）算大墙大地面
const LADDER = [16, 32, 48, 64, 96, 128, 160, 192, 224, 256, 320, 384, 448, 512, 640, 768, 896, 1024, 1280, 1536, 1792, 2048]; // 都是 4 的倍数，显卡块压缩要
const STEP = (MOB ? [2 ** -12, 2 ** -10] : [2 ** -13, 2 ** -11]).map((v) => v * STEPK); // 几何格子：最细、最粗（米）

sharp.concurrency(1);
const t0 = Date.now();
await MeshoptEncoder.ready; await MeshoptDecoder.ready;
// 顶点流用 meshopt 第 1 版编码（three 0.188 自带的解码器认得），比第 0 版小
const enc1 = { ...MeshoptEncoder, ready: MeshoptEncoder.ready, supported: true, encodeGltfBuffer: (s, c, z, m) => (m === 'ATTRIBUTES' ? MeshoptEncoder.encodeVertexBufferLevel(new Uint8Array(s.buffer, s.byteOffset, s.byteLength), c, z, 3, 1) : MeshoptEncoder.encodeGltfBuffer(s, c, z, m)) };
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': enc1, 'meshopt.decoder': MeshoptDecoder });

// ---------- 读入（坏贴图引用先摘掉，照抄 v2） ----------
function repairGlb(buf) {
  const jsonLen = buf.readUInt32LE(12); const json = JSON.parse(buf.subarray(20, 20 + jsonLen).toString('utf8'));
  const broken = new Set((json.textures || []).map((t, i) => [t, i]).filter(([t]) => t.source === undefined && !Object.values(t.extensions || {}).some((e) => e && e.source !== undefined)).map(([, i]) => i));
  const removed = [];
  const walk = (ob, where) => { if (!ob || typeof ob !== 'object') return; for (const [k, v] of Object.entries(ob)) { if (v && typeof v === 'object' && !Array.isArray(v) && typeof v.index === 'number' && /texture$/i.test(k) && broken.has(v.index)) { removed.push(`${where}/${k}`); delete ob[k]; continue; } walk(v, `${where}/${k}`); } };
  (json.materials || []).forEach((m, i) => walk(m, m.name || `材质${i}`));
  if (!removed.length) return { buf, removed };
  let js = Buffer.from(JSON.stringify(json), 'utf8'); js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 0x20)]);
  const rest = buf.subarray(20 + jsonLen); const head = Buffer.alloc(20);
  head.write('glTF', 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(20 + js.length + rest.length, 8); head.writeUInt32LE(js.length, 12); head.write('JSON', 16);
  return { buf: Buffer.concat([head, js, rest]), removed };
}
const { buf: inBuf, removed: repaired } = repairGlb(fs.readFileSync(inPath));
const doc = await io.readBinary(new Uint8Array(inBuf));
const root = doc.getRoot();
const saved = {};                 // 每样省了多少（字节是压前的原图字节，或者条数）
const log = { subst: [], merged: [], solid: [], shrunk: 0, dropNormal: [], dropOrm: [], tufts: [], textures: [] };

// ---------- 工具函数 ----------
const imgName = (t) => (t?.getName() || t?.getURI() || '').replace(/\.(png|jpe?g|webp)$/i, '');
const s2l = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const rmsOf = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += (a[i] - b[i]) ** 2; return Math.sqrt(s / a.length); };
const isDup = (e) => Object.keys(e || {}).length > 0;
const compose = (t, r, s) => { const [x, y, z, w] = r; const [a, b, c] = s; return [(1 - 2 * (y * y + z * z)) * a, 2 * (x * y + z * w) * a, 2 * (x * z - y * w) * a, 0, 2 * (x * y - z * w) * b, (1 - 2 * (x * x + z * z)) * b, 2 * (y * z + x * w) * b, 0, 2 * (x * z + y * w) * c, 2 * (y * z - x * w) * c, (1 - 2 * (x * x + y * y)) * c, 0, t[0], t[1], t[2], 1]; };
const mul = (a, b) => { const r = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let i = 0; i < 4; i++) for (let k = 0; k < 4; k++) r[c * 4 + i] += a[k * 4 + i] * b[c * 4 + k]; return r; };
const det3 = (m) => m[0] * (m[5] * m[10] - m[6] * m[9]) - m[4] * (m[1] * m[10] - m[2] * m[9]) + m[8] * (m[1] * m[6] - m[2] * m[5]);
const xf = (m, p) => [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]];
/** 一个节点画出来的每一份的世界矩阵：普通 1 份，实例 n 份，骨骼用第一根骨头摆的位置 */
function matricesOf(n) {
  const sk = n.getSkin();
  if (sk) { const j = sk.listJoints()[0], ib = sk.getInverseBindMatrices(); return [ib ? mul(j.getWorldMatrix(), ib.getElement(0, [])) : j.getWorldMatrix()]; }
  const W = n.getWorldMatrix(), b = n.getExtension('EXT_mesh_gpu_instancing'); if (!b) return [W];
  const T = b.getAttribute('TRANSLATION'), R = b.getAttribute('ROTATION'), S = b.getAttribute('SCALE'), c = (T || R || S).getCount(), out = [];
  for (let i = 0; i < c; i++) out.push(mul(W, compose(T ? T.getElement(i, []) : [0, 0, 0], R ? R.getElement(i, []) : [0, 0, 0, 1], S ? S.getElement(i, []) : [1, 1, 1])));
  return out;
}
const triCount = (p) => Math.floor((p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION')?.getCount() || 0) / 3);

/** 外框只按真正用到的顶点量：删减过的树叶会留下没人用的废顶点，压的时候清掉不算挪位 */
function usedBox(p) {
  const a = p.getAttribute('POSITION'), I = p.getIndices()?.getArray(), n = a.getCount(), use = new Uint8Array(n); let c = I ? 0 : n;
  if (I) for (const i of I) if (!use[i]) { use[i] = 1; c++; }
  if (c === n || !c) return [a.getMinNormalized([]), a.getMaxNormalized([])];
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9], e = []; for (let i = 0; i < n; i++) if (use[i]) { a.getElement(i, e); for (let k = 0; k < 3; k++) { if (e[k] < lo[k]) lo[k] = e[k]; if (e[k] > hi[k]) hi[k] = e[k]; } }
  return [lo, hi];
}
// ---------- 0. 压前照一张相，压后比 ----------
/** 每个有名字的节点一条。量化会给有孩子或会动的节点添一个没名字的子节点挂网格，所以没名字的网格算在父节点头上。 */
function snapshot(d) {
  const r = d.getRoot(), nodes = [], owner = (n) => { let q = n; while (q && !q.getName() && q.getParentNode()) q = q.getParentNode(); return q; };
  const rec = new Map();
  for (const n of r.listNodes()) {
    const k = owner(n); if (!rec.has(k)) { rec.set(k, { name: k.getName(), extras: JSON.stringify(k.getExtras() || {}), parent: '', mesh: 0, tris: 0, copies: 0, uv1: 0, skin: 0, light: 0, box: null, mats: [] }); nodes.push(rec.get(k)); }
    const e = rec.get(k);
    let up = k.getParentNode(); while (up && !up.getName()) up = up.getParentNode(); e.parent = up ? up.getName() : '';
    if (n.getSkin()) e.skin++; if (n.getExtension('KHR_lights_punctual')) e.light++;
    const me = n.getMesh(); if (!me) continue;
    e.mesh++; const Ms = matricesOf(n); e.copies += Ms.length;
    for (const p of me.listPrimitives()) {
      e.tris += triCount(p); if (p.getAttribute('TEXCOORD_1')) e.uv1++; e.mats.push(p.getMaterial()?.getName() || '');
      const [lo, hi] = usedBox(p);
      for (const M of Ms) for (let c = 0; c < 8; c++) { const q = xf(M, [c & 1 ? hi[0] : lo[0], c & 2 ? hi[1] : lo[1], c & 4 ? hi[2] : lo[2]]); e.box ||= [...q, ...q]; for (let i = 0; i < 3; i++) { e.box[i] = Math.min(e.box[i], q[i]); e.box[i + 3] = Math.max(e.box[i + 3], q[i]); } }
    }
    e.mats.sort();
  }
  const anims = r.listAnimations().map((a) => ({ name: a.getName(), extras: JSON.stringify(a.getExtras() || {}), ch: a.listChannels().map((c) => { const q = c.getTargetNode(); return `${q ? owner(q).getName() : '?'}/${c.getTargetPath()}`; }).sort() }));
  const ex = (l) => l.map((x) => (isDup(x.getExtras()) ? `${x.getName()} ${JSON.stringify(x.getExtras())}` : '')).filter(Boolean).sort();
  return { nodes, anims, meshNames: r.listNodes().map((n) => n.getMesh()?.getName()).filter(Boolean).sort(), meshExtras: ex(r.listNodes().map((n) => n.getMesh()).filter(Boolean)), sceneExtras: ex(r.listScenes()), matExtras: [...new Set(ex(r.listMaterials()))], cams: r.listCameras().length };
}
const before = snapshot(doc);
/** 逐个比，返回少了什么。tufts：准许摘掉网格的节点名 */
function compare(a, b, tufts) {
  const bad = []; const say = (s) => bad.push(s);
  const bag = (l) => { const m = new Map(); for (const n of l) { if (!m.has(n.name)) m.set(n.name, []); m.get(n.name).push(n); } return m; };
  const B = bag(b.nodes);
  if (a.nodes.length !== b.nodes.length) say(`节点数 ${a.nodes.length} → ${b.nodes.length}`);
  for (const n of a.nodes) {
    const c = B.get(n.name); const m = c && (c.find((x) => !x.used && x.extras === n.extras && x.parent === n.parent && x.tris === n.tris) || c.find((x) => !x.used));
    if (!m) { say(`节点没了：${n.name}`); continue; } m.used = true;
    if (m.extras !== n.extras) say(`属性变了：${n.name}`);
    if (m.parent !== n.parent) say(`换了父节点：${n.name}`);
    if (tufts.has(n.name)) continue;
    for (const [k, w] of [['mesh', '网格'], ['tris', '三角'], ['copies', '份数'], ['uv1', '第二套贴图坐标'], ['skin', '骨骼'], ['light', '灯']]) if (m[k] !== n[k]) say(`${w} ${n[k]} → ${m[k]}：${n.name}`);
    if (m.mats.join('|') !== n.mats.join('|')) say(`材质名变了：${n.name}`);
    if (n.box && m.box) { const d = Math.max(...n.box.map((v, i) => Math.abs(v - m.box[i]))), size = Math.max(...[0, 1, 2].map((i) => n.box[i + 3] - n.box[i])); if (d > Math.max(0.004, size * 1e-4)) say(`挪了 ${(d * 1000).toFixed(1)} mm：${n.name}`); }
  }
  for (const [k, w] of [['anims', '动画'], ['meshNames', '网格名'], ['meshExtras', '网格属性'], ['sceneExtras', '场景属性'], ['cams', '相机']]) if (JSON.stringify(a[k]) !== JSON.stringify(b[k]) && !(k.startsWith('mesh') && tufts.size)) say(`${w}变了`);
  return bad;
}

// ---------- 1. 材质替换表（室内石砖、草坪调色，照抄 v2；草簇默认不摘，--drop-tufts 才摘） ----------
const subst = SUBST ? JSON.parse(fs.readFileSync(SUBST, 'utf8')) : { rules: [] };
const castle = SUBST ? path.resolve(path.dirname(SUBST), '..') : '';
// 认图不认名：底色图和 assets/textures/<表里写的那套> 的原图长得一样才算中。新画的图沿用旧名字，不会被换掉
const refs = new Map();
async function looksLike(m, x) {
  const t = m.getBaseColorTexture(); if (!t?.getImage()) return false;
  for (const s of x.texture_contains || []) {
    const f = path.join(castle, 'assets/textures', s, `${s}_color.jpg`); if (!refs.has(s)) { if (!fs.existsSync(f)) { console.error(`认图用的原图没有：${f}。缺了它，换石砖、换草坪会悄悄不做，所以停下`); process.exit(2); } refs.set(s, await sharp(f).removeAlpha().resize(64, 64, { fit: 'fill' }).raw().toBuffer()); }
    const a = refs.get(s); if (a && rmsOf(a, await sharp(t.getImage()).removeAlpha().resize(64, 64, { fit: 'fill' }).raw().toBuffer()) < 5) return true;
  }
  return false;
}
const matching = async (rule) => { const L = []; for (const m of root.listMaterials()) if (await looksLike(m, rule.match || {})) L.push(m); return L; };
const matNodes = new Map();
for (const n of root.listNodes()) for (const p of n.getMesh()?.listPrimitives() || []) { const m = p.getMaterial(); if (m) (matNodes.get(m) || matNodes.set(m, new Set()).get(m)).add(n); }
const inScope = (sc, n) => { if (!sc || sc.all) return true; const ex = n.getExtras() || {}; if ((sc.blocks || []).includes(BLOCK) || (sc.blocks || []).includes(ex.module)) return true; const rm = String(ex.room || ''), lb = String(ex.label_zh || '') + n.getName(); return (sc.or_room_prefix || []).some((s) => rm.startsWith(s)) || (sc.or_label_contains || []).some((s) => lb.includes(s)); };
const grass = new Set();
for (const rule of subst.rules || []) {
  if (rule.id === 'H21_室内石砖') {
    const mats = (await matching(rule)).filter((m) => [...(matNodes.get(m) || [])].some((n) => inScope(rule.scope, n))); if (!mats.length) continue;
    const have = root.listMaterials().find((m) => !mats.includes(m) && /floor_tiles_06/.test(imgName(m.getBaseColorTexture()))); let set;
    if (have) set = { c: have.getBaseColorTexture(), n: have.getNormalTexture(), o: have.getMetallicRoughnessTexture(), occ: have.getOcclusionTexture() };
    else {
      const d = path.join(castle, 'assets/textures/floor_tiles_06'), F = (x) => path.join(d, `floor_tiles_06_${x}.jpg`);
      const ro = await sharp(F('rough')).greyscale().raw().toBuffer({ resolveWithObject: true }), W = ro.info.width, H = ro.info.height, ao = await sharp(F('ao')).greyscale().resize(W, H).raw().toBuffer(), lo = Math.round(0.38 * 255), orm = Buffer.alloc(W * H * 3);
      for (let i = 0; i < W * H; i++) { orm[i * 3] = ao[i]; orm[i * 3 + 1] = Math.max(lo, ro.data[i]); }
      const tx = (name, buf, mime) => doc.createTexture(name).setImage(new Uint8Array(buf)).setMimeType(mime);
      set = { c: tx('floor_tiles_06_color', fs.readFileSync(F('color')), 'image/jpeg'), n: tx('floor_tiles_06_normal_gl', fs.readFileSync(F('normal_gl')), 'image/jpeg'), o: tx('floor_tiles_06_orm', await sharp(orm, { raw: { width: W, height: H, channels: 3 } }).png().toBuffer(), 'image/png') }; set.occ = set.o;
    }
    for (const m of mats) {
      const users = [...matNodes.get(m)], hit = users.filter((n) => inScope(rule.scope, n)); let target = m;
      if (hit.length < users.length) { target = m.clone().setName(m.getName()); for (const n of hit) for (const p of n.getMesh().listPrimitives()) if (p.getMaterial() === m) p.setMaterial(target); }
      target.setBaseColorTexture(set.c).setNormalTexture(set.n).setMetallicRoughnessTexture(set.o).setOcclusionTexture(set.occ || null).setBaseColorFactor([1, 1, 1, 1]).setRoughnessFactor(1).setMetallicFactor(0);
      log.subst.push(`H21 ${m.getName()}（${hit.length}/${users.length} 个节点）`);
    }
  } else if (rule.id === 'H24_草坪') {
    const w = rule.web || {}, sat = w['饱和度'] ?? 0.85, dry = w['枯黄混色']?.颜色 || [0.36, 0.31, 0.15], mix = Math.min(0.12, w['枯黄混色']?.最多 ?? 0.2);
    for (const m of await matching(rule)) {
      const t = m.getBaseColorTexture(); if (t?.getImage() && !grass.has(t)) {
        const { data, info } = await sharp(t.getImage()).modulate({ saturation: sat }).removeAlpha().raw().toBuffer({ resolveWithObject: true });
        for (let i = 0; i < data.length; i += 3) for (let k = 0; k < 3; k++) data[i + k] = Math.round(data[i + k] * (1 - mix) + dry[k] * 255 * mix);
        t.setImage(new Uint8Array(await sharp(data, { raw: { width: info.width, height: info.height, channels: 3 } }).png({ compressionLevel: 1 }).toBuffer())).setMimeType('image/png'); grass.add(t);
      }
      log.subst.push(`H24 ${m.getName()}`);
    }
  } else if (rule.id === 'H24_稀疏草簇' && DROP_TUFTS) {
    const mt = rule.match || {};
    for (const n of root.listNodes()) {
      const nm = n.getName() || '', mn = n.getMesh()?.getName() || ''; if (!n.getMesh() || (mt['排除名含'] || ['叶丛']).some((s) => nm.includes(s)) || (n.getExtras() || {}).anim) continue;
      if (!((mt.object_name_contains || []).some((s) => nm.includes(s)) || (mt.mesh_name_contains || []).some((s) => mn.includes(s)))) continue;
      const M = matricesOf(n)[0], s = Math.cbrt(Math.abs(det3(M))); const ext = Math.max(...n.getMesh().listPrimitives().flatMap((p) => { const a = p.getAttribute('POSITION'), lo = a.getMin([]), hi = a.getMax([]); return hi.map((v, i) => (v - lo[i]) * s); }));
      if (ext <= (mt['最大尺寸_m'] ?? 1.5)) { log.tufts.push(nm); n.setMesh(null); }
    }
  }
}

// ---------- 2. 认图：内容一样的合一份（sha256 一样，或尺寸一样、512 点下逐点比几乎没差） ----------
const info = new Map(); // 贴图 -> {w, h, bytes, sig, sha}
/** 颜色和透明分开缩。sharp 直接缩四通道会先把颜色乘上透明度存成 8 位，雾、丝网这种很透的图颜色就偏了 */
async function resz(buf, W, H, w, h, kernel) {
  if (W === w && H === h) return Buffer.from(buf);
  const n = W * H, rgb = Buffer.alloc(n * 3), al = Buffer.alloc(n), out = Buffer.alloc(w * h * 4, 255); let op = true;
  for (let i = 0; i < n; i++) { rgb[i * 3] = buf[i * 4]; rgb[i * 3 + 1] = buf[i * 4 + 1]; rgb[i * 3 + 2] = buf[i * 4 + 2]; if ((al[i] = buf[i * 4 + 3]) < 255) op = false; }
  const R = await sharp(rgb, { raw: { width: W, height: H, channels: 3 } }).resize(w, h, { fit: 'fill', kernel }).raw().toBuffer(), A = op ? null : await sharp(al, { raw: { width: W, height: H, channels: 1 } }).resize(w, h, { fit: 'fill', kernel }).toColourspace('b-w').raw().toBuffer();
  if (R.length !== w * h * 3 || (A && A.length !== w * h)) throw new Error('缩图通道数不对');
  for (let i = 0; i < w * h; i++) { out[i * 4] = R[i * 3]; out[i * 4 + 1] = R[i * 3 + 1]; out[i * 4 + 2] = R[i * 3 + 2]; if (A) out[i * 4 + 3] = A[i]; }
  return out;
}
const shaOf = (t) => crypto.createHash('sha256').update(t.getImage()).digest('hex').slice(0, 16);
const clear = new Set(root.listMaterials().filter((m) => m.getAlphaMode() !== 'OPAQUE' && m.getBaseColorTexture()?.getImage()).map((m) => shaOf(m.getBaseColorTexture()))); // 真的用到透明的图
let lastFull = [];
/** 原尺寸四通道；透明的地方先填上旁边的颜色 */
async function fullOf(t) {
  if (lastFull[0] === t) return lastFull[1];
  const { data, info: f } = await sharp(t.getImage()).toColourspace('srgb').ensureAlpha().raw().toBuffer({ resolveWithObject: true }); if (f.channels !== 4) throw new Error('读图通道数不对');
  if (clear.has(shaOf(t))) bleed(data, f.width, f.height); else for (let i = 3; i < data.length; i += 4) data[i] = 255;
  lastFull = [t, { d: data, w: f.width, h: f.height }]; return lastFull[1];
}
for (const t of root.listTextures()) {
  const im = t.getImage(); if (!im) continue;
  const md = await sharp(im).metadata();
  info.set(t, { w: md.width, h: md.height, bytes: im.byteLength, sha: shaOf(t), sig: await fullOf(t).then((f) => resz(f.d, f.w, f.h, 64, 64, 'cubic')), alpha: !!md.hasAlpha });
}
const slots = (m) => { // 材质上的每个贴图位：{t, ti, kind, set}
  const L = []; const add = (t, ti, kind, set) => { if (t) L.push({ t, ti, kind, set }); };
  add(m.getBaseColorTexture(), m.getBaseColorTextureInfo(), 'color', (x) => m.setBaseColorTexture(x)); add(m.getEmissiveTexture(), m.getEmissiveTextureInfo(), 'glow', (x) => m.setEmissiveTexture(x));
  add(m.getNormalTexture(), m.getNormalTextureInfo(), 'normal', (x) => m.setNormalTexture(x)); add(m.getMetallicRoughnessTexture(), m.getMetallicRoughnessTextureInfo(), 'orm', (x) => m.setMetallicRoughnessTexture(x)); add(m.getOcclusionTexture(), m.getOcclusionTextureInfo(), 'ao', (x) => m.setOcclusionTexture(x));
  for (const e of m.listExtensions()) for (const k of ['Transmission', 'Clearcoat', 'ClearcoatRoughness', 'ClearcoatNormal', 'SheenColor', 'SheenRoughness', 'Specular', 'SpecularColor', 'Thickness', 'Iridescence', 'Anisotropy']) { const g = e[`get${k}Texture`]; if (g) add(g.call(e), e[`get${k}TextureInfo`].call(e), /Color/.test(k) ? 'extColor' : /Normal/.test(k) ? 'normal' : 'ext', (x) => e[`set${k}Texture`](x)); }
  return L;
};
{
  const reps = []; const to = new Map(); let bytes = 0;
  for (const [t, i] of [...info].sort((a, b) => b[1].w * b[1].h - a[1].w * a[1].h)) {
    let r = reps.find((q) => info.get(q).sha === i.sha);
    if (!r) for (const q of reps) { const j = info.get(q); if (j.w !== i.w || j.h !== i.h || clear.has(j.sha) !== clear.has(i.sha) || rmsOf(j.sig, i.sig) > 0.8) continue; const [a, b] = await Promise.all([q, t].map((z) => sharp(z.getImage()).ensureAlpha().resize(Math.min(512, i.w), Math.min(512, i.h), { fit: 'fill' }).raw().toBuffer())); if (rmsOf(a, b) < 1.2) { r = q; break; } }
    if (r) { to.set(t, r); bytes += i.bytes; } else reps.push(t);
  }
  for (const m of root.listMaterials()) for (const s of slots(m)) if (to.has(s.t)) s.set(to.get(s.t));
  for (const [t, r] of to) { log.merged.push(`${imgName(t)} → ${imgName(r)}`); info.delete(t); t.dispose(); }
  saved.合并重复贴图 = { 张: to.size, 原字节: bytes };
}

/** 材质的底色在 n×n 下长什么样：图 x 颜色系数 */
const lookOf = (sig, n, f) => { const L = new Float32Array(n * n * 4); for (let i = 0; i < n * n; i++) { for (let k = 0; k < 3; k++) { const v = (sig ? s2l(sig[i * 4 + k] / 255) : 1) * f[k]; L[i * 4 + k] = 255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * Math.min(1, v) ** (1 / 2.4) - 0.055); } L[i * 4 + 3] = (sig ? sig[i * 4 + 3] / 255 : 1) * f[3]; } return L; };
const looks = new Map(root.listMaterials().map((m) => [m, { sig: info.get(m.getBaseColorTexture())?.sig, f: m.getBaseColorFactor() }]));

// ---------- 3. 量每米多少点 ----------
/** 连成一片的面：同位置的点焊起来再并查集。返回每个三角的片号和每片的第二长边（本地单位，按 M 摆到世界里量） */
function patches(pos, idx, M) {
  const n = pos.length / 3, key = new Map(), rep = new Int32Array(n), W = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const p = xf(M, [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]]); W.set(p, i * 3); const k = `${Math.round(p[0] * 500)},${Math.round(p[1] * 500)},${Math.round(p[2] * 500)}`; const q = key.get(k); if (q === undefined) { key.set(k, i); rep[i] = i; } else rep[i] = q; }
  const up = Int32Array.from({ length: n }, (_, i) => i), find = (x) => { while (up[x] !== x) { up[x] = up[up[x]]; x = up[x]; } return x; };
  for (let i = 0; i < idx.length; i += 3) { const a = find(rep[idx[i]]), b = find(rep[idx[i + 1]]), c = find(rep[idx[i + 2]]); up[b] = a; up[find(c)] = a; }
  const box = new Map();
  for (let i = 0; i < idx.length; i++) { const v = idx[i], r = find(rep[v]); let b = box.get(r); if (!b) box.set(r, (b = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9])); for (let k = 0; k < 3; k++) { const x = W[v * 3 + k]; if (x < b[k]) b[k] = x; if (x > b[k + 3]) b[k + 3] = x; } }
  const second = new Map(); for (const [r, b] of box) second.set(r, [b[3] - b[0], b[4] - b[1], b[5] - b[2]].sort((x, y) => y - x)[1]);
  return { W, tri: (i) => second.get(find(rep[idx[i]])) };
}
/** 图集里每一朵、每一片（贴图坐标连成一片的）占多大：[[宽, 高, 面积]] */
function pieces(uv, W, idx) {
  const n = uv.length / 2, key = new Map(), up = new Int32Array(n), find = (x) => { while (up[x] !== x) { up[x] = up[up[x]]; x = up[x]; } return x; };
  for (let i = 0; i < n; i++) { const k = `${Math.round(uv[i * 2] * 2048)},${Math.round(uv[i * 2 + 1] * 2048)},${Math.round(W[i * 3] * 500)},${Math.round(W[i * 3 + 1] * 500)},${Math.round(W[i * 3 + 2] * 500)}`, q = key.get(k); if (q === undefined) { key.set(k, i); up[i] = i; } else up[i] = q; }
  for (let i = 0; i + 2 < idx.length; i += 3) { const a = find(idx[i]), b = find(idx[i + 1]); up[b] = a; up[find(idx[i + 2])] = a; }
  const m = new Map(); for (let i = 0; i + 2 < idx.length; i += 3) { const r = find(idx[i]); let b = m.get(r); if (!b) m.set(r, (b = [9, 9, -9, -9, 0])); for (let k = 0; k < 3; k++) { const u = uv[idx[i + k] * 2], v = uv[idx[i + k] * 2 + 1]; b[0] = Math.min(b[0], u); b[1] = Math.min(b[1], v); b[2] = Math.max(b[2], u); b[3] = Math.max(b[3], v); } const a = idx[i] * 3, b1 = idx[i + 1] * 3, c = idx[i + 2] * 3, e = [0, 1, 2].map((k) => W[b1 + k] - W[a + k]), f = [0, 1, 2].map((k) => W[c + k] - W[a + k]); b[4] += Math.hypot(e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]) / 2; }
  return [...m.values()].map((b) => [b[2] - b[0], b[3] - b[1], b[4]]);
}
const ATLAS = /花卡|叶卡|图集|atlas/i;
const floatOf = (a) => { const arr = a.getArray(); if (arr instanceof Float32Array) return arr; const n = a.getElementSize(), out = new Float32Array(a.getCount() * n), el = []; for (let i = 0; i < a.getCount(); i++) { a.getElement(i, el); out.set(el, i * n); } return out; };
const HB = 8, HN = 260; // 直方图：每翻一倍 8 格，从 2^-10 起
// 每个 (材质, 坐标层, 变换) 一张直方图：要多少点边长（贴图按正方形算）-> 面积；另记每米点数用的 r
const hist = new Map(); const hkey = (m, ch, sx, sy) => `${root.listMaterials().indexOf(m)}|${ch}|${sx}|${sy}`;
const matIdx = new Map(root.listMaterials().map((m, i) => [m, i]));
const xform = (ti) => { const e = ti?.getExtension('KHR_texture_transform'); return e ? { ch: e.getTexCoord() ?? ti.getTexCoord(), s: e.getScale() } : { ch: ti?.getTexCoord() || 0, s: [1, 1] }; };
const meshUse = new Map(); for (const n of root.listNodes()) { const me = n.getMesh(); if (me) (meshUse.get(me) || meshUse.set(me, []).get(me)).push(...matricesOf(n)); }
const meshScale = new Map(); // 网格 -> 用到它的最大缩放（取整格子要用）
for (const [me, Ms] of meshUse) {
  const sc = Ms.map((M) => Math.cbrt(Math.abs(det3(M))) || 1); meshScale.set(me, Math.max(...sc));
  const groups = new Map(); sc.forEach((s, i) => { const k = Math.round(Math.log2(s) * 4); const g = groups.get(k) || groups.set(k, { s, n: 0, M: Ms[i] }).get(k); g.n++; });
  const bl = [1e9, 1e9, 1e9], bh = [-1e9, -1e9, -1e9]; for (const p of me.listPrimitives()) { const a = p.getAttribute('POSITION'), u = a.getMin([]), v = a.getMax([]); for (let k = 0; k < 3; k++) { bl[k] = Math.min(bl[k], u[k]); bh[k] = Math.max(bh[k], v[k]); } }
  const extL = Math.max(1e-4, ...bh.map((v, k) => v - bl[k]));
  for (const p of me.listPrimitives()) {
    const m = p.getMaterial(), P = p.getAttribute('POSITION'); if (!m || !P || p.getMode() !== 4) continue; const leafy = m.getAlphaMode() === 'MASK'; // 镂空的都是花、叶、草：花毯连成一大片，也不算大墙
    const combos = new Map(); for (const s of slots(m)) { const x = xform(s.ti); combos.set(`${matIdx.get(m)}|${x.ch}|${x.s[0]}|${x.s[1]}`, x); } if (!combos.size) continue;
    const pos = floatOf(P), idx = p.getIndices()?.getArray() || Uint32Array.from({ length: P.getCount() }, (_, i) => i);
    const g0 = [...groups.values()][0], pt = patches(pos, idx, g0.M), W = pt.W;
    for (const [hk, x] of combos) {
      const U = p.getAttribute(`TEXCOORD_${x.ch}`); if (!U) continue; const uv = floatOf(U), us = Math.abs(x.s[0] * x.s[1]);
      let h = hist.get(hk); if (!h) hist.set(hk, (h = { need: new Float64Array(HN), r: new Float64Array(HN), area: 0, pc: [], in01: true }));
      if (m.getAlphaMode() !== 'OPAQUE' || ATLAS.test(m.getName())) { let lo = 9, hi = -9; for (const v of uv) { if (v < lo) lo = v; if (v > hi) hi = v; } if (hi - lo > 1.02) h.in01 = false; else { const k = Ms.length; for (const q of pieces(uv, W, idx)) h.pc.push([q[0], q[1], q[2] * k]); } }
      for (let i = 0; i + 2 < idx.length; i += 3) {
        const a = idx[i] * 3, b = idx[i + 1] * 3, c = idx[i + 2] * 3, ax = W[b] - W[a], ay = W[b + 1] - W[a + 1], az = W[b + 2] - W[a + 2], bx = W[c] - W[a], by = W[c + 1] - W[a + 1], bz = W[c + 2] - W[a + 2];
        const A = Math.hypot(ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx) / 2; if (!(A > 1e-9)) continue;
        const u0 = idx[i] * 2, u1 = idx[i + 1] * 2, u2 = idx[i + 2] * 2, Au = Math.abs((uv[u1] - uv[u0]) * (uv[u2 + 1] - uv[u0 + 1]) - (uv[u2] - uv[u0]) * (uv[u1 + 1] - uv[u0 + 1])) / 2 * us; if (!(Au > 1e-12)) continue;
        const r = Math.sqrt(Au / A), sec = pt.tri(i);
        for (const g of groups.values()) { const f = g.s / g0.s, w = A * f * f * g.n, tgt = Math.max(sec * f >= BIG_M && !leafy ? FAR : NEAR, Math.min(OBJMAX, OBJ / (extL * g.s))); const bin = (v) => Math.max(0, Math.min(HN - 1, Math.round((Math.log2(v) + 10) * HB))); h.need[bin(tgt * f / r)] += w; h.r[bin(r / f)] += w; h.area += w; }
      }
    }
  }
}
const quant = (arr, tot, q) => { let s = 0; for (let i = 0; i < HN; i++) { s += arr[i]; if (s >= tot * q) return 2 ** (i / HB - 10); } return 0; };
// 每张图：各材质分别取中间值，再取最大的那个材质（共用一张图时，小件不会被大地面拖糊）
const texUse = new Map(); // 贴图 -> {need, r, kinds, opaque, mats}
for (const m of root.listMaterials()) for (const s of slots(m)) {
  const x = xform(s.ti), h = hist.get(`${matIdx.get(m)}|${x.ch}|${x.s[0]}|${x.s[1]}`);
  const u = texUse.get(s.t) || texUse.set(s.t, { need: 0, r: 0, area: 0, kinds: new Set(), opaque: true, mats: [] }).get(s.t);
  u.kinds.add(s.kind); u.mats.push(m); if (s.kind === 'color' && m.getAlphaMode() !== 'OPAQUE') u.opaque = false;
  if (!h || !h.area) continue; const nd = quant(h.need, h.area, 0.5) * (['color', 'glow', 'extColor'].includes(s.kind) ? 1 : DATAK);
  if (h.in01 && h.pc.length >= 6 && s.kind === 'color') { // 至少 6 朵、片，算图集：按面积排，最小的那一成不管，其余每个长边至少剩 PIECE 点
    const i = info.get(s.t), L = h.pc.map((q) => [Math.max(q[0] * i.w, q[1] * i.h) / Math.max(i.w, i.h), q[2]]).filter((q) => q[0] > 0.004).sort((a, b) => a[0] - b[0]), tot = L.reduce((z, q) => z + q[1], 0); let c = 0, at = 0; for (const q of L) { c += q[1]; at = q[0]; if (c >= tot * 0.1) break; }
    if (at) { u.floor = Math.max(u.floor || 0, PIECE / at); u.pieceSize = at; u.pieces = L.length; u.card = true; }
  }
  if (s.kind === 'color' && m.getAlphaMode() === 'MASK') u.card = true;
  if (nd > u.need) { u.need = nd; u.r = quant(h.r, h.area, 0.5); } u.area += h.area;
}

// ---------- 4. 定边长、去掉看不出来的 ----------
const edges = EDGES ? JSON.parse(fs.readFileSync(EDGES, 'utf8'))[tier] || {} : {};
const raw = async (t, w, h) => { const f = await fullOf(t); return resz(f.d, f.w, f.h, w, h, 'lanczos3'); };
const dims = (i, e) => { const k = e / Math.max(i.w, i.h), r4 = (v) => Math.max(4, Math.round(v * k / 4) * 4); return i.w >= i.h ? [e, r4(i.h)] : [r4(i.w), e]; };
/** 缩到 (w,h) 再放回来，和原来差多少；透明的地方颜色不算 */
async function loss(buf, W, H, w, h, useA) {
  const b = await resz(await resz(buf, W, H, w, h, 'lanczos3'), w, h, W, H, 'cubic');
  let s = 0, n = 0, sa = 0; for (let i = 0; i < buf.length; i += 4) { const a = useA ? buf[i + 3] / 255 : 1; n += a; for (let k = 0; k < 3; k++) s += a * (buf[i + k] - b[i + k]) ** 2; if (useA) sa += (buf[i + 3] - b[i + 3]) ** 2; }
  return Math.max(Math.sqrt(s / Math.max(1, n * 3)), Math.sqrt(sa / (buf.length / 4)) / 2);
}
const means = (buf, lin) => { const s = [0, 0, 0, 0], q = [0, 0, 0, 0], n = buf.length / 4; for (let i = 0; i < buf.length; i += 4) for (let k = 0; k < 4; k++) { const v = buf[i + k]; s[k] += lin && k < 3 ? s2l(v / 255) : v / 255; q[k] += v; } const mu = q.map((v) => v / n), sd = [0, 0, 0, 0]; for (let i = 0; i < buf.length; i += 4) for (let k = 0; k < 4; k++) sd[k] += (buf[i + k] - mu[k]) ** 2; return { mean: s.map((v) => v / n), sd: sd.map((v) => Math.sqrt(v / n)) }; };
const todo = new Map(); // 贴图 -> {buf, w, h, kind, alpha, px, ppm}
const cut = (k, i) => { (saved[k] ||= { 张: 0, 原字节: 0 }).张++; saved[k].原字节 += i.bytes; };
for (const [t, u] of texUse) {
  const i = info.get(t); if (!i) continue;
  const full = Math.max(i.w, i.h), kind = u.kinds.has('color') || u.kinds.has('glow') || u.kinds.has('extColor') ? 'color' : u.kinds.has('normal') ? 'normal' : 'data', useA = kind === 'color' && !u.opaque && i.alpha;
  const small = await raw(t, ...dims(i, Math.min(256, Math.max(16, full - (full % 4))))), st = means(small, kind === 'color');
  const kid = u.mats.some((m) => /^KID/.test(m.getName()) || (/(^|_)KID/.test(BLOCK) && /[\u4e00-\u9fff]/.test(m.getName()))); // 孩子的房间：漆面、绸缎、木头的反光全靠凹凸和粗糙度，都留着，大小不低于上一版
  // 4a. 纯色 → 颜色；没起伏的法线、没变化的粗糙度 → 去掉
  if (kind === 'color' && Math.max(st.sd[0], st.sd[1], st.sd[2]) < 2.2 && (!useA || st.sd[3] < 1)) {
    for (const m of u.mats) { if (m.getBaseColorTexture() === t) { const f = m.getBaseColorFactor(); m.setBaseColorFactor([f[0] * st.mean[0], f[1] * st.mean[1], f[2] * st.mean[2], f[3] * (useA ? st.mean[3] : 1)]).setBaseColorTexture(null); } if (m.getEmissiveTexture() === t) { const f = m.getEmissiveFactor(); m.setEmissiveFactor([0, 1, 2].map((k) => f[k] * st.mean[k])).setEmissiveTexture(null); } for (const s of slots(m)) if (s.t === t) u.keep = true; }
    if (!u.keep) { log.solid.push(imgName(t)); cut('纯色贴图换成颜色', i); continue; }
  }
  if (kind === 'normal') {
    let tilt = 0; for (let k = 0; k < small.length; k += 4) tilt += Math.hypot(small[k] / 127.5 - 1, small[k + 1] / 127.5 - 1); tilt = tilt / (small.length / 4) * Math.max(...u.mats.map((m) => (m.getNormalTexture() === t ? m.getNormalScale() : 1)));
    const glossy = u.mats.some((m) => !m.getMetallicRoughnessTexture() && m.getRoughnessFactor() < 0.35);
    if (!kid && tilt < (!FARB && u.area > 20 ? 0.014 : glossy ? 0.02 : 0.03)) { for (const m of u.mats) for (const s of slots(m)) if (s.t === t) s.set(null); log.dropNormal.push(`${imgName(t)} ${tilt.toFixed(3)}`); cut('看不出凹凸的法线去掉', i); continue; }
  }
  if (kind === 'data' && !u.kinds.has('ext')) {
    const ao = u.mats.some((m) => m.getOcclusionTexture() === t), flat = (!ao || (st.sd[0] < 9 && st.mean[0] > 0.9)) && (!u.kinds.has('orm') || (st.sd[1] < 12 && st.sd[2] < 12));
    if (flat && !kid) { for (const m of u.mats) { if (m.getMetallicRoughnessTexture() === t) m.setRoughnessFactor(m.getRoughnessFactor() * st.mean[1]).setMetallicFactor(m.getMetallicFactor() * st.mean[2]).setMetallicRoughnessTexture(null); if (m.getOcclusionTexture() === t) m.setOcclusionTexture(null); } log.dropOrm.push(imgName(t)); cut('没变化的粗糙度图去掉', i); continue; }
  }
  // 4b. 够用的最小边长
  const used = u.area * u.r * u.r; // 一共铺了几遍图。连四分之一遍都不到，就是大图只用一小角（如 0.2 平米的跑道胶垫），不值得给足
  if (!u.card && used > 0 && used < 0.25) { u.need *= Math.max(0.4, Math.sqrt(used / 0.25)); (saved.只用一小角的图少给 ||= { 张: 0 }).张++; }
  const soft = kind === 'color' && !useA && Math.max(st.sd[0], st.sd[1], st.sd[2]) < 16; if (soft && used > 2) u.need = Math.max(u.need, Math.min(OLDPX, u.need * 1.5)); // 反复铺的淡花纹石头、灰浆：点数低了，压缩的小方块会露出来
  if (kind === 'color' && !useA && !u.card && !kid && u.r > 0) {
    if (!OUT && !soft && u.area > 20) u.need = Math.max(u.need || 0, Math.min(OLDPX, FLOORP / u.r)); // 室内大片、花纹对比强的（黑大理石、拼花地板、马赛克）：人就站在上面看，不能当远处大墙
    if (OUT && u.area > 100) { const lo = OLDPX * 0.42; u.need = Math.min(u.need || 64, Math.max(OUTP / u.r, lo)); u.need = Math.max(u.need, lo); } // 室外大片平的（白砖围墙、草地、城堡外墙）：先从这里省；小图（430 点以下）省不了几 KB 还会糊（干草、树篱叶面），反而给到 430
  }
  if (kind !== 'color' && !FARB && !kid && u.area > 20) u.need = Math.max((u.need || 0) / DATAK * 0.5, OLDPX * 0.22); // 大片的凹凸和粗糙度（马赛克的砖缝和亮面、地板木缝）先给足，平缓的后面自己会缩回去
  let need = (u.need || 64) * Math.max(i.w, i.h) / Math.sqrt(i.w * i.h); if (u.card) need *= CARD; need = Math.max(need, edges[i.sha] || 0, u.floor || 0);
  let e = LADDER.find((x) => x >= Math.max(need * 0.87, (u.floor || 0) * 0.99)) || MAXPX; /* 一般的放宽一成多，每朵每片的点数不放宽 */ const byNeed = Math.min(e, kind === 'color' ? MAXPX : OLDPX / 2); e = byNeed; // 凹凸、粗糙度封顶到上一版的 512（手机 256）
  if (kid) e = Math.max(e, kind === 'color' ? KIDPX : KIDPX / 2); // 不够大就用原图那么大；也不走下面的「再小一档」
  const tiny = useA && full <= OLDPX / 4 && full >= 128; if (tiny) e = Math.max(e, full); // 带透明的小图（小鱼、蝴蝶这类）原图才 256 点，原样留着，省不了几 KB
  if (e > full) e = LADDER.filter((x) => x <= full).pop() || LADDER[0]; // 不放大
  if (LEAFPX && useA && !kid && e > LEAFPX) { (saved.花叶图封顶 ||= { 张: 0 }).张++; e = LEAFPX; }
  if (FLATPX && kind === 'color' && !useA && !kid && used > 4 && e > FLATPX) { (saved.不透明图封顶 ||= { 张: 0 }).张++; e = FLATPX; }
  // 4c. 再小一档也看不出的，再小一档（原图本来就糊、或者很平的）
  let [w, h] = dims(i, e), buf = await raw(t, w, h); const W0 = w, H0 = h, b0 = buf, thr = kind === 'color' ? Math.min(RMS, Math.max(0.7, 0.25 * Math.max(st.sd[0], st.sd[1], st.sd[2]))) /* 花纹本来就淡的图，门槛跟着收，不然细颗粒会被抹平 */ : kind === 'normal' ? (FARB ? RMS * 1.75 : Math.min(RMS * 1.75, 0.3 * Math.max(st.sd[0], st.sd[1]))) /* 地板木缝、马赛克鼓面、屋面的棱：凹凸浅，按它自己的深浅比 */ : FARB ? RMS * 3 : Math.min(RMS * 3, 0.3 * Math.max(st.sd[0], st.sd[1], st.sd[2])), e0 = e;
  if (!(edges[i.sha] > 0) && !kid && !tiny) for (let k = LADDER.indexOf(e) - 1; k >= 0; k--) { if (LADDER[k] < (u.floor || 0) * 0.95 || LADDER[k] < (kind === 'color' ? Math.max(e0 / 2, OLDPX / 4) : e0 / 4)) break; /* 底色最多缩一半，不低于 256（手机 128）：墙布的花边、淡木纹整张图平均下来差得小，眼睛却看得出 */ const [a, b] = dims(i, LADDER[k]); if (await loss(b0, W0, H0, a, b, useA) >= thr) break; e = LADDER[k]; w = a; h = b; }
  if (e !== e0) { buf = await raw(t, w, h); log.shrunk++; (saved.再小也看不出的缩小 ||= { 张: 0, 少的点: 0 }).张++; saved.再小也看不出的缩小.少的点 += W0 * H0 - w * h; }
  if (!useA && i.alpha) (saved.去掉没用的透明通道 ||= { 张: 0 }).张++;
  todo.set(t, { buf, w, h, kind, useA, r: u.r, soft, kid });
  log.textures.push({ name: imgName(t), sha: i.sha, kind, src: `${i.w}x${i.h}`, need: Math.round(need), px: e, byNeed: e0, ppm: Math.round(Math.sqrt(w * h) * u.r), area: +u.area.toFixed(2), ...(u.floor ? { 每朵点数: Math.round(u.pieceSize * e), 朵: u.pieces } : {}), alpha: useA, mats: u.mats.map((m) => m.getName()).slice(0, 4), _t: t });
}

// ---------- 5. 摘没人用的坐标和颜色 ----------
{
  let uv = 0, zero = 0, col = 0;
  for (const me of root.listMeshes()) for (const p of me.listPrimitives()) {
    const m = p.getMaterial(), used = new Set(m ? slots(m).map((s) => xform(s.ti).ch) : []), keep = Math.max(p.getAttribute('TEXCOORD_1') ? 1 : -1, KEEPUV.has(m?.getName()) ? 0 : -1, ...used, -1);
    for (const s of p.listSemantics()) {
      const q = /^(TEXCOORD|COLOR)_(\d+)$/.exec(s); if (!q) continue;
      if (q[1] === 'TEXCOORD' && +q[2] > keep) { p.setAttribute(s, null); uv++; }
      if (q[1] === 'COLOR') { const a = p.getAttribute(s); const f = +q[2] > 0 || (a.getMinNormalized([]).every((v) => v > 0.996)); if (f) { p.setAttribute(s, null); col++; } } // 第二套顶点色网页不读；全白的等于没有
    }
    const u0 = p.getAttribute('TEXCOORD_0'); if (u0 && keep >= 1 && !used.has(0)) { p.setAttribute('TEXCOORD_0', doc.createAccessor().setType('VEC2').setArray(new Float32Array(u0.getCount() * 2)).setBuffer(root.listBuffers()[0])); zero++; }
    if (p.getAttribute('TANGENT') && !m?.getNormalTexture()) { p.setAttribute('TANGENT', null); uv++; }
  }
  saved.没人读的坐标和顶点色 = { 层: uv + col, 清零: zero };
}
await doc.transform(weld(), dedup({ propertyTypes: ['Accessor', 'Texture'] }), prune({ propertyTypes: ['Accessor', 'Texture', 'Buffer'], keepLeaves: true, keepAttributes: true, keepIndices: true, keepSolidTextures: true, keepExtras: true }), resample(), reorder({ encoder: MeshoptEncoder, target: 'size' }));

// ---------- 6. 几何取整 ----------
const pxOf = new Map([...todo].map(([t, x]) => [t, Math.max(x.w, x.h)]));
let kept0 = 0, moved = 0;
for (const me of root.listMeshes()) {
  const prims = me.listPrimitives(); if (!prims.length) continue;
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (const p of prims) { const a = p.getAttribute('POSITION').getMin([]), b = p.getAttribute('POSITION').getMax([]); for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], a[k]); hi[k] = Math.max(hi[k], b[k]); } }
  const S = meshScale.get(me) || 1, ext = Math.max(...hi.map((v, k) => v - lo[k]), 1e-6), want = Math.min(STEP[1], Math.max(STEP[0], ext * S / 2048 * STEPK)) / S; let step = 2 ** Math.floor(Math.log2(want) + 1e-9);
  while (ext / 2 / step > 32000) step *= 2;
  const reach = Math.max(...lo.map(Math.abs), ...hi.map(Math.abs)); let off = [0, 0, 0];
  if (reach / step > 32700) { off = lo.map((v, k) => Math.round((v + hi[k]) / 2 / step) * step); moved++; } else kept0++; // 装得下就不挪原点：节点原点留在建模放的地方
  const scale = step * 32767;
  for (const n of me.listParents()) {
    if (!(n instanceof GNode)) continue;
    const sk = n.getSkin(), bt = n.getExtension('EXT_mesh_gpu_instancing'), T = [scale, 0, 0, 0, 0, scale, 0, 0, 0, 0, scale, 0, ...off, 1];
    if (sk) { const s2 = sk.clone(), ib = sk.getInverseBindMatrices().clone(); for (let i = 0; i < ib.getCount(); i++) ib.setElement(i, mul(ib.getElement(i, []), T)); n.setSkin(s2.setInverseBindMatrices(ib)); continue; }
    if (bt) {
      const b2 = bt.clone(), tr = bt.getAttribute('TRANSLATION')?.clone(), ro = bt.getAttribute('ROTATION'), c = (tr || ro || bt.getAttribute('SCALE')).getCount(), buf = root.listBuffers()[0];
      const t2 = new Float32Array(c * 3), s2 = new Float32Array(c * 3);
      for (let i = 0; i < c; i++) { const t = tr ? tr.getElement(i, []) : [0, 0, 0], r = ro ? ro.getElement(i, []) : [0, 0, 0, 1], s = bt.getAttribute('SCALE') ? bt.getAttribute('SCALE').getElement(i, []) : [1, 1, 1]; t2.set(xf(compose(t, r, s), off), i * 3); s2.set(s.map((v) => v * scale), i * 3); }
      b2.setAttribute('TRANSLATION', doc.createAccessor().setType('VEC3').setArray(t2).setBuffer(buf)); b2.setAttribute('SCALE', doc.createAccessor().setType('VEC3').setArray(s2).setBuffer(buf)); n.setExtension('EXT_mesh_gpu_instancing', b2); continue;
    }
    const anim = n.listParents().some((p) => p instanceof AnimationChannel && ['translation', 'rotation', 'scale'].includes(p.getTargetPath())); let tgt = n;
    if (n.listChildren().length || anim) { tgt = doc.createNode('').setMesh(me); n.addChild(tgt).setMesh(null); }
    tgt.setMatrix(mul(tgt.getMatrix(), T));
  }
  for (const p of prims) {
    const vol = p.getMaterial()?.getExtension('KHR_materials_volume'); if (vol?.getThicknessFactor() > 0) p.setMaterial(p.getMaterial().clone().setExtension('KHR_materials_volume', vol.clone().setThicknessFactor(vol.getThicknessFactor() / scale)));
    const qpos = (a, o3) => { const src = floatOf(a), d = new Int16Array(src.length); for (let i = 0; i < src.length; i++) d[i] = Math.round((src[i] - o3[i % 3]) / step); return doc.createAccessor(a.getName()).setType('VEC3').setArray(d).setNormalized(true).setBuffer(a.getBuffer()); };
    p.setAttribute('POSITION', qpos(p.getAttribute('POSITION'), off)); for (const g of p.listTargets()) if (g.getAttribute('POSITION')) g.setAttribute('POSITION', qpos(g.getAttribute('POSITION'), [0, 0, 0]));
    // 贴图坐标：取整到半个点。在 0–1 里的存 16 位，铺很多遍的存浮点但把看不出的尾数抹掉
    const m = p.getMaterial(), px = Math.max(64, ...(m ? slots(m).map((s) => pxOf.get(s.t) || 0) : [0]));
    for (const s of p.listSemantics()) {
      if (!s.startsWith('TEXCOORD_')) continue; const a = p.getAttribute(s), src = floatOf(a), bits = s === 'TEXCOORD_1' ? 14 : Math.min(14, Math.ceil(Math.log2(px * 2))), K = 2 ** bits; let in01 = true; for (const v of src) if (!(v >= 0 && v <= 1)) { in01 = false; break; }
      const d = in01 ? Uint16Array.from(src, (v) => Math.min(65535, Math.round(v * K) * (65536 / K))) : Float32Array.from(src, (v) => Math.round(v * K) / K);
      p.setAttribute(s, doc.createAccessor(a.getName()).setType('VEC2').setArray(d).setNormalized(in01).setBuffer(a.getBuffer()));
    }
    const ix = p.getIndices(); if (ix && p.getAttribute('POSITION').getCount() < 65535) ix.setArray(new Uint16Array(ix.getArray()));
  }
}
doc.createExtension(KHRMeshQuantization).setRequired(true);
await doc.transform(quantize({ pattern: /^(COLOR|WEIGHTS|JOINTS)(_\d+)?$/, patternTargets: /^(NORMAL|TANGENT)$/, cleanup: false }), dedup({ propertyTypes: ['Accessor', 'Skin'], keepUniqueNames: true }), prune({ propertyTypes: ['Accessor', 'Skin', 'Material', 'Texture', 'ExtensionProperty'], keepLeaves: true, keepAttributes: true, keepIndices: true, keepSolidTextures: true, keepExtras: true }));
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });

// ---------- 7. 压贴图 ----------
/** 透明处填上旁边的颜色：不填的话缩小、压块时叶子边会发黑 */
function bleed(buf, w, h) {
  const lv = [{ w, h, c: new Float32Array(w * h * 3), a: new Float32Array(w * h) }];
  for (let i = 0; i < w * h; i++) { const a = buf[i * 4 + 3] / 255; lv[0].a[i] = a; for (let k = 0; k < 3; k++) lv[0].c[i * 3 + k] = buf[i * 4 + k] * a; }
  while (lv.at(-1).w > 1 || lv.at(-1).h > 1) { const p = lv.at(-1), W = Math.max(1, p.w >> 1), H = Math.max(1, p.h >> 1), q = { w: W, h: H, c: new Float32Array(W * H * 3), a: new Float32Array(W * H) }; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { let n = 0; for (let dy = 0; dy < 2; dy++) for (let dx = 0; dx < 2; dx++) { const X = Math.min(p.w - 1, x * 2 + dx), Y = Math.min(p.h - 1, y * 2 + dy), j = Y * p.w + X; q.a[y * W + x] += p.a[j]; for (let k = 0; k < 3; k++) q.c[(y * W + x) * 3 + k] += p.c[j * 3 + k]; n++; } q.a[y * W + x] /= n; for (let k = 0; k < 3; k++) q.c[(y * W + x) * 3 + k] /= n; } lv.push(q); }
  for (let l = lv.length - 1; l >= 0; l--) { const q = lv[l], up = lv[l + 1]; for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) { const j = y * q.w + x, a = q.a[j]; for (let k = 0; k < 3; k++) { const bg = up ? up.c[(Math.min(up.h - 1, y >> 1) * up.w + Math.min(up.w - 1, x >> 1)) * 3 + k] : 0; q.c[j * 3 + k] = up ? q.c[j * 3 + k] + (1 - a) * bg : a > 0 ? q.c[j * 3 + k] / a : 128; } } }
  for (let i = 0; i < w * h; i++) if (buf[i * 4 + 3] < 250) for (let k = 0; k < 3; k++) buf[i * 4 + k] = Math.max(0, Math.min(255, Math.round(lv[0].c[i * 3 + k])));
}
let gpu = 0, hits = 0;
for (const t of root.listTextures()) {
  const x = todo.get(t); if (!x) continue; const b = Buffer.from(x.buf);
  if (!x.useA) for (let i = 3; i < b.length; i += 4) b[i] = 255;
  if (x.kind === 'normal') for (let i = 0; i < b.length; i += 4) { const v = [b[i] / 127.5 - 1, b[i + 1] / 127.5 - 1, b[i + 2] / 127.5 - 1], l = Math.hypot(...v) || 1; for (let k = 0; k < 3; k++) b[i + k] = Math.round((v[k] / l + 1) * 127.5); }
  const q = x.kind === 'color' ? (x.useA ? Math.min(255, QC + 40) : x.soft ? Math.min(255, QC + 110) : QC) /* 淡花纹的石头、灰浆画质低了会起色块 */ : x.kind === 'normal' ? Math.min(255, QC + 32) : Math.max(x.kid ? 112 : 64, QC - 48);
  const op = { isUASTC: false, compressionLevel: 3, qualityLevel: q, generateMipmap: true, isKTX2File: true, isPerceptual: x.kind === 'color', isSetKTX2SRGBTransferFunc: x.kind === 'color', ...(x.kind === 'normal' ? { isNormalMap: true } : {}) };
  const key = crypto.createHash('sha1').update(b).update(JSON.stringify([x.w, x.h, op])).digest('hex'), cf = CACHE && path.join(CACHE, `${key}.ktx2`); let out;
  if (cf && fs.existsSync(cf)) { out = fs.readFileSync(cf); hits++; } else { out = await encodeToKTX2(b, { ...op, imageDecoder: async () => ({ data: new Uint8Array(b), width: x.w, height: x.h }) }); if (cf) { fs.mkdirSync(CACHE, { recursive: true }); fs.writeFileSync(`${cf}.${process.pid}`, out); fs.renameSync(`${cf}.${process.pid}`, cf); } }
  t.setImage(new Uint8Array(out)).setMimeType('image/ktx2').setURI(''); gpu += x.w * x.h * 4 / 3; x.out = out.byteLength; const e = log.textures.find((z) => z._t === t); if (e) e.bytes = out.byteLength;
}
if (root.listTextures().length) doc.createExtension(KHRTextureBasisu).setRequired(true);
for (const e of log.textures) delete e._t;

// ---------- 8. 写出、读回、逐个比 ----------
fs.mkdirSync(path.dirname(outPath), { recursive: true });
await io.write(outPath, doc);
/** 每个小网格的位置、法线、坐标原来各存一条，每条带一段两百字节的说明；同一类的拼成一条，数据一位不变 */
{
  const b = fs.readFileSync(outPath), jl = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + jl).toString('utf8')), bin = b.subarray(28 + jl), use = new Map();
  const tag = (a, k) => { const v = j.accessors[a]?.bufferView; if (v !== undefined && !use.has(v)) use.set(v, k); };
  for (const m of j.meshes || []) for (const p of m.primitives) { for (const [k, a] of Object.entries(p.attributes)) tag(a, k); if (p.indices !== undefined) tag(p.indices, 'I'); for (const t of p.targets || []) for (const [k, a] of Object.entries(t)) tag(a, `变形${k}`); }
  for (const n of j.nodes || []) for (const [k, a] of Object.entries(n.extensions?.EXT_mesh_gpu_instancing?.attributes || {})) tag(a, k);
  const G = new Map(), views = [], at = new Map(), parts = []; let len = 0, big = 0;
  const put = (d) => { const o = len; parts.push(d); len += d.length; const p = (4 - (len % 4)) % 4; if (p) { parts.push(Buffer.alloc(p)); len += p; } return o; };
  j.bufferViews.forEach((v, i) => { const e = v.extensions?.EXT_meshopt_compression, k = e ? [use.get(i) || '别的', e.mode, e.filter, e.byteStride, v.byteStride, v.target].join('|') : `单${i}`; (G.get(k) || G.set(k, []).get(k)).push(i); });
  for (const L of G.values()) {
    const v = j.bufferViews[L[0]], e = v.extensions?.EXT_meshopt_compression;
    if (!e) { at.set(L[0], [views.length, 0]); views.push({ ...v, buffer: 0, byteOffset: put(bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength)) }); continue; }
    const S = e.byteStride, ds = L.map((i) => { const x = j.bufferViews[i].extensions.EXT_meshopt_compression, d = new Uint8Array(x.count * S); MeshoptDecoder.decodeGltfBuffer(d, x.count, S, bin.subarray(x.byteOffset || 0, (x.byteOffset || 0) + x.byteLength), x.mode); return d; });
    const all = Buffer.concat(ds), n = all.length / S, z = L.length === 1 ? bin.subarray(e.byteOffset || 0, (e.byteOffset || 0) + e.byteLength) : Buffer.from(enc1.encodeGltfBuffer(new Uint8Array(all), n, S, e.mode)); let q = 0;
    L.forEach((i, k) => { at.set(i, [views.length, q]); q += ds[k].length; });
    views.push({ ...v, buffer: 1, byteOffset: big, byteLength: all.length, extensions: { EXT_meshopt_compression: { ...e, buffer: 0, byteOffset: put(z), byteLength: z.length, count: n } } }); big += all.length + (4 - (all.length % 4)) % 4;
  }
  for (const a of j.accessors) { if (a.bufferView === undefined) continue; const [v, o0] = at.get(a.bufferView); a.bufferView = v; a.byteOffset = (a.byteOffset || 0) + o0; if (!a.byteOffset) delete a.byteOffset; if (a.normalized === false) delete a.normalized; }
  for (const im of j.images || []) if (im.bufferView !== undefined) im.bufferView = at.get(im.bufferView)[0];
  const short = (v) => { for (let p = 6; p < 10; p++) { const x = +v.toPrecision(p); if (Math.fround(x) === Math.fround(v)) return x; } return v; }; // 单精度下一模一样的最短写法
  for (const n of j.nodes) for (const k of ['translation', 'rotation', 'scale', 'matrix']) if (n[k]) n[k] = n[k].map(short);
  saved.同类数据拼成一条 = { 条数前: j.bufferViews.length, 条数后: views.length };
  j.bufferViews = views; j.buffers[0].byteLength = len; if (j.buffers[1]) j.buffers[1].byteLength = big;
  let js = Buffer.from(JSON.stringify(j), 'utf8'); js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 0x20)]);
  const h = Buffer.alloc(20), h2 = Buffer.alloc(8); h.write('glTF', 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + js.length + len, 8); h.writeUInt32LE(js.length, 12); h.write('JSON', 16); h2.writeUInt32LE(len, 0); h2.write('BIN\0', 4, 'latin1');
  saved.同类数据拼成一条.省字节 = b.length - (28 + js.length + len); fs.writeFileSync(outPath, Buffer.concat([h, js, h2, ...parts]));
}
const back = await io.read(outPath), after = snapshot(back), bad = compare(before, after, new Set(log.tufts));
// 每个材质的底色压完还是不是原来那张：解开 KTX2，和压前各缩到 64x64 比
{
  const BASIS = (await import(new URL('./node_modules/ktx2-encoder/dist/basis/basis_encoder.js', import.meta.url).href)).default, B = await BASIS(); B.initializeBasis();
  const seen = new Map(), L0 = root.listMaterials(), L1 = back.getRoot().listMaterials(); let worst = [0, ''];
  if (L0.length !== L1.length) bad.push(`材质数 ${L0.length} → ${L1.length}`);
  for (let i = 0; i < Math.min(L0.length, L1.length); i++) {
    const a = looks.get(L0[i]), m = L1[i], t = m.getBaseColorTexture(); if (!a) continue; let sig, n = 64;
    if (t) {
      if (!seen.has(t)) { const K = new B.KTX2File(new Uint8Array(t.getImage())); const W = K.getWidth(), H = K.getHeight(), lv = 0, w = Math.max(1, W >> lv), h = Math.max(1, H >> lv); K.startTranscoding(); const d = new Uint8Array(K.getImageTranscodedSizeInBytes(lv, 0, 0, 13)); if (!K.transcodeImage(d, lv, 0, 0, 13, 0, -1, -1)) throw new Error('KTX2 解不开'); K.close(); K.delete(); const q = Math.min(64, w, h); seen.set(t, { n: q, sig: await resz(d, w, h, q, q, 'cubic') }); }
      ({ sig, n } = seen.get(t));
    }
    const s0 = a.sig && n < 64 ? await resz(a.sig, 64, 64, n, n, 'cubic') : a.sig, x = lookOf(s0, n, a.f), y = lookOf(sig, n, m.getBaseColorFactor()), op = m.getAlphaMode() === 'OPAQUE'; let s = 0, w = 0; const mu = [0, 0, 0], g = [0, 0, 0, 0, 0];
    for (let j = 0; j < x.length; j += 4) { const c = op ? 1 : x[j + 3]; w += c; for (let k = 0; k < 3; k++) { s += c * (x[j + k] - y[j + k]) ** 2; mu[k] += c * (x[j + k] - y[j + k]); } const p = x[j] + 2 * x[j + 1] + x[j + 2], q = y[j] + 2 * y[j + 1] + y[j + 2]; g[0] += c * p; g[1] += c * q; g[2] += c * p * p; g[3] += c * q * q; g[4] += c * p * q; }
    const d = Math.sqrt(s / Math.max(1e-6, w * 3)), mean = Math.max(...mu.map((v) => Math.abs(v / Math.max(1e-6, w)))); const like = (g[4] * w - g[0] * g[1]) / Math.sqrt(Math.max(1e-6, (g[2] * w - g[0] ** 2) * (g[3] * w - g[1] ** 2))); if (d > worst[0]) worst = [+d.toFixed(1), m.getName(), +like.toFixed(2)];
    if (mean > 8 || (d > 12 && like < 0.8)) // 平均颜色偏了，或者图案对不上（同一张图缩小后图案相似度都在 0.9 以上）
      bad.push(`材质的底色变了（差 ${d.toFixed(1)}，平均差 ${mean.toFixed(1)}，图案像 ${like.toFixed(2)}）：${m.getName()}`);
  }
  log.底色最大差 = worst;
}
const non = back.getRoot().listTextures().filter((t) => t.getMimeType() !== 'image/ktx2').length; if (non) bad.push(`${non} 张贴图没压成 KTX2`);
const texB = back.getRoot().listTextures().reduce((s, t) => s + t.getImage().byteLength, 0), outB = fs.statSync(outPath).size;
const res = { in: inPath, out: outPath, tier, block: BLOCK, inMB: +(fs.statSync(inPath).size / 1e6).toFixed(2), outMB: +(outB / 1e6).toFixed(3), texMB: +(texB / 1e6).toFixed(3), geoMB: +((outB - texB) / 1e6).toFixed(3), gpuTexMB: +(gpu / 1e6).toFixed(1), textures: back.getRoot().listTextures().length, materials: back.getRoot().listMaterials().length, seconds: Math.round((Date.now() - t0) / 1000), peakRSSMB: Math.round(process.resourceUsage().maxRSS / 1024), params: { NEAR, FAR, CARD, OBJ, PIECE, MAXPX, DATAK, QC, RMS }, repaired, 原点没挪的网格: kept0, 原点挪了的网格: moved, cacheHits: hits, saved, log, bad };
if (statPath) { fs.mkdirSync(path.dirname(statPath), { recursive: true }); fs.writeFileSync(statPath, JSON.stringify(res, null, 1)); }
console.log(`${path.basename(inPath)} [${tier}] ${res.inMB} → ${res.outMB} MB（贴图 ${res.texMB}，几何 ${res.geoMB}）；贴图 ${res.textures} 张，显存 ${res.gpuTexMB} MB；合并 ${log.merged.length}、纯色 ${log.solid.length}、去法线 ${log.dropNormal.length}、去粗糙度 ${log.dropOrm.length}、再缩 ${log.shrunk}；${res.seconds} 秒，内存 ${res.peakRSSMB} MB；${bad.length ? `少了 ${bad.length} 样：${bad.slice(0, 5).join('；')}` : '一个没丢'}`);
if (bad.length) { fs.renameSync(outPath, `${outPath}.不合格`); process.exit(1); } // 不出包

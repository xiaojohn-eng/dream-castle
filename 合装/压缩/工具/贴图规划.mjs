// 全场贴图规划：读各块桌面档 glb（只读），把材质的贴图按内容 hash 归成「套」，跨块共用的只算一次；
// 相近的合成一套（同一张法线、底色图案相近 → 用同一套图，颜色差用 baseColorFactor 补）；
// 按面积分排序留前 N 套（默认 60），其余：能找到相近的就借那一套（加色调），找不到就转纯色。
// 叶子、绿篱、草、带透明的贴图例外：不合并、不占 60 套，单列。
// 留下的套写进贴图库（合装/压缩/贴图库/<hash16>.<扩展名>），压缩时各块都用库里同一张图，压出来字节相同，网页只下一次。
// 用法：node 贴图规划.mjs <输出规划.json> [--max 60] [--small 0.6] [--med 2.0] [块...]
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import sharp from 'sharp';
sharp.concurrency(1);

const argv = process.argv.slice(2);
const opt = (k, d) => { const i = argv.indexOf(k); if (i < 0) return d; const v = argv[i + 1]; argv.splice(i, 2); return v; };
const LEAFMAX = +opt('--leafmax', 8);     // 不透明的绿篱、草、叶子：全场共用几套
const MAX = +opt('--max', 60), SMALL_M = +opt('--small', 0.6), MED_M = +opt('--med', 2.0);
const ALIAS_D = +opt('--alias', 0.5);   // 图案距离（0–2，相关系数距离）小于它算相近
const [outPlan, ...blocksArg] = argv;
const G = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../../..', import.meta.url).pathname).replace(/\/$/, ''));
const SRC = path.join(G, 'blender/out');
const LIB = path.join(G, '合装/压缩/贴图库');
const BLOCKS = blocksArg.length ? blocksArg : ['SHELL_A', 'SHELL_B', 'ATR', 'F1A', 'F1B', 'F1C', 'F2L', 'F2RA', 'F2RB', 'KID', 'RAIN', 'ROOF', 'SITE_A', 'SITE_B', 'SITE_C', 'FTN', 'PLAY', 'ZOO'];
const LEAF = /leaf|leaves|foliage|hedge|fern|grass|petal|flower|plant|calathea|ivy|bush|shrub|绿篱|叶|草|花|藤/i;
const KEEP_COLOR = /canvas|painting|picture|poster|book|label|sign|画|书|牌|字|海报|地图|map_/i;
const METAL = /metal|steel|iron|brass|copper|chrome|金属|铸铁|铜|不锈钢|铁艺|^铁|金色|银色/i;      // 金属转纯色几乎看不出差别
const FEATURE = /图集|壁画|彩画|钟面|canvas|painting|城堡壁画|canine|retriever|deer|小鹿|body|animal|动物|羊驼|alpaca|pony|rabbit|兔|鹿|狗|猫/i; // 孩子要看的图案和动物：加分
const stem = (s) => (s || '').toLowerCase().replace(/\.(png|jpe?g)$/, '').replace(/_(color|col|diff|diffuse|basecolor|albedo|nor|normal).*$/, '').replace(/[_-]?\d+[a-z]?$/, '').replace(/_(dim|bluish|natural|dark|light|cr)$/, '');
const subst = JSON.parse(fs.readFileSync(path.join(G, '渲染/材质替换表.json'), 'utf8'));
const H21 = subst.rules.find((r) => r.id === 'H21_室内石砖');

function readGlb(p) {
  const b = fs.readFileSync(p);
  const jl = b.readUInt32LE(12); const js = JSON.parse(b.subarray(20, 20 + jl).toString('utf8'));
  const binOff = 20 + jl + 8; return { js, b, binOff };
}
function mat4(n) {
  if (n.matrix) return n.matrix.slice();
  const [x, y, z, w] = n.rotation || [0, 0, 0, 1], [sx, sy, sz] = n.scale || [1, 1, 1], t = n.translation || [0, 0, 0];
  return [(1 - 2 * (y * y + z * z)) * sx, (2 * (x * y + z * w)) * sx, (2 * (x * z - y * w)) * sx, 0,
    (2 * (x * y - z * w)) * sy, (1 - 2 * (x * x + z * z)) * sy, (2 * (y * z + x * w)) * sy, 0,
    (2 * (x * z + y * w)) * sz, (2 * (y * z - x * w)) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, t[0], t[1], t[2], 1];
}
function mul(a, b) { const o = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; }
const srgb2lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);

const images = new Map(); // hash -> {bytes, mime, name, ext, src:{file, off, len}, feat, mean}
const mats = [];          // {block, name, level, leaf, size, c, n, o, alpha}
for (const blk of BLOCKS) {
  const file = path.join(SRC, `${blk}.glb`);
  if (!fs.existsSync(file)) { console.log(`缺 ${blk}.glb，跳过`); continue; }
  const { js, b, binOff } = readGlb(file);
  const imgHash = (js.images || []).map((im) => {
    if (im.bufferView === undefined) return null;
    const bv = js.bufferViews[im.bufferView]; const off = binOff + (bv.byteOffset || 0);
    const data = b.subarray(off, off + bv.byteLength);
    const h = crypto.createHash('sha256').update(data).digest('hex').slice(0, 16);
    if (!images.has(h)) images.set(h, { bytes: bv.byteLength, mime: im.mimeType, name: im.name || '', src: { file, off, len: bv.byteLength }, blocks: new Set() });
    images.get(h).blocks.add(blk);
    return h;
  });
  const texImg = (ti) => { const t = js.textures?.[ti]; if (!t) return null; let s = t.source; for (const e of Object.values(t.extensions || {})) if (e && e.source !== undefined) s = e.source; return s === undefined ? null : imgHash[s]; };
  const size = new Map();
  // 平铺判断：底色用的那层 UV 跨度 > 1.2（或贴图变换缩放 > 1.2）算平铺材质；跨度在 0–1 内的是模型自带图集，不能换成别的图
  const uvSpan = new Map();
  for (const me of js.meshes || []) for (const pr of me.primitives) {
    if (pr.material === undefined) continue; const mt = js.materials[pr.material];
    const ch = mt.pbrMetallicRoughness?.baseColorTexture?.texCoord ?? mt.normalTexture?.texCoord ?? 0;
    const a = js.accessors[pr.attributes[`TEXCOORD_${ch}`]]; if (!a || !a.max) continue;
    uvSpan.set(pr.material, Math.max(uvSpan.get(pr.material) || 0, a.max[0] - a.min[0], a.max[1] - a.min[1]));
  }
  // 动物：节点或它的上级 extras 带 anim=animal/fish/bird/butterfly，或带 species，就算动物（孩子要看，一只都不转纯色）
  const ANIM = new Set(['animal', 'fish', 'bird', 'butterfly', 'birds', 'butterflies']);
  const walk = (ni, P, animal = false) => {
    const n = js.nodes[ni]; const M = mul(P, mat4(n));
    const ex = n.extras || {};
    animal = animal || ANIM.has(ex.anim) || ex.species !== undefined || ex.x_species !== undefined;
    if (n.mesh !== undefined && (animal || n.skin !== undefined)) for (const pr of js.meshes[n.mesh].primitives) if (pr.material !== undefined) animalMat.add(pr.material);
    if (n.mesh !== undefined) {
      const s = [0, 1, 2].map((c) => Math.hypot(M[c * 4], M[c * 4 + 1], M[c * 4 + 2]));
      for (const pr of js.meshes[n.mesh].primitives) {
        const a = js.accessors[pr.attributes.POSITION]; if (pr.material === undefined || !a.max) continue;
        const ext = Math.max(...[0, 1, 2].map((k) => (a.max[k] - a.min[k]) * s[k]));
        size.set(pr.material, Math.max(size.get(pr.material) || 0, ext));
      }
    }
    for (const c of n.children || []) walk(c, M, animal);
  };
  const animalMat = new Set();
  const I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  for (const sc of js.scenes || []) for (const r of sc.nodes) walk(r, I);
  (js.materials || []).forEach((m, mi) => {
    const pbr = m.pbrMetallicRoughness || {};
    const c = pbr.baseColorTexture ? texImg(pbr.baseColorTexture.index) : null;
    const n = m.normalTexture ? texImg(m.normalTexture.index) : null;
    const o = pbr.metallicRoughnessTexture ? texImg(pbr.metallicRoughnessTexture.index) : null;
    const occ = m.occlusionTexture ? texImg(m.occlusionTexture.index) : null;
    if (!c && !n && !o) return;
    const sz = size.get(mi) ?? 0;
    const names = [c, n, o].filter(Boolean).map((h) => images.get(h).name).join(' ');
    const leaf = (m.alphaMode && m.alphaMode !== 'OPAQUE') || LEAF.test(`${m.name} ${names}`);
    const keepColor = KEEP_COLOR.test(`${m.name} ${names}`);
    let level = sz >= MED_M ? 'big' : sz >= SMALL_M ? 'med' : 'small';
    const animal = animalMat.has(mi);
    if (level === 'small' && (leaf || keepColor || animal) && c) level = 'med';
    // 范围内块的室内石材按表换成 floor_tiles_06（用块里已有的那一套，见下）
    const h21 = H21 && H21.scope.blocks.includes(blk) && ((H21.match.material_name_contains || []).some((s) => (m.name || '').includes(s)) || (H21.match.texture_contains || []).some((s) => names.includes(s)));
    const tt = (pbr.baseColorTexture || m.normalTexture || {}).extensions?.KHR_texture_transform?.scale || [1, 1];
    const tiling = (uvSpan.get(mi) || 0) > 1.2 || Math.max(...tt) > 1.2;
    mats.push({ block: blk, name: m.name, level, leaf, tiling, animal, alpha: (m.alphaMode || 'OPAQUE') !== 'OPAQUE', keepColor, size: sz, c, n, o, occ, h21, factor: pbr.baseColorFactor || [1, 1, 1, 1] });
  });
  console.log(`${blk}：材质 ${(js.materials || []).length}，图 ${(js.images || []).length}`);
}

// 底色图特征：8×8 灰度（去均值、归一）+ 线性均色
async function feat(h) {
  const im = images.get(h); if (im.feat) return im;
  const { file, off, len } = im.src; const fd = fs.openSync(file, 'r'); const buf = Buffer.alloc(len); fs.readSync(fd, buf, 0, len, off); fs.closeSync(fd);
  const { data } = await sharp(buf).resize(8, 8, { fit: 'fill' }).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const g = [], mean = [0, 0, 0, 0];
  for (let i = 0; i < data.length; i += 4) { g.push(0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]); for (let k = 0; k < 4; k++) mean[k] += k < 3 ? srgb2lin(data[i + k] / 255) : data[i + k] / 255; }
  const mu = g.reduce((a, b) => a + b, 0) / g.length; const sd = Math.sqrt(g.reduce((a, b) => a + (b - mu) ** 2, 0) / g.length) || 1;
  im.feat = g.map((v) => (v - mu) / sd); im.mean = mean.map((v) => v / 64); im.sd = sd;
  return im;
}
const dist = (a, b) => 1 - a.feat.reduce((s, v, i) => s + v * b.feat[i], 0) / a.feat.length; // 0 相同，2 相反

// floor_tiles_06 那一套（的目标）
const ft = mats.find((m) => m.c && /floor_tiles_06/.test(images.get(m.c).name) && !m.h21);
for (const m of mats) if (m.h21 && ft) { m.c = ft.c; m.n = ft.n; m.o = ft.o; m.occ = ft.occ; m.h21set = true; }

// 套 = 以底色图为准（没有底色就以法线为准）
const sets = new Map();
const keyOf = (m) => m.c || m.n || m.o;
for (const m of mats) {
  if (m.level === 'small') { m.act = 'solid'; continue; }
  if (m.animal && m.leaf && !m.alpha) m.leaf = false; // 动物的毛（名字里带 grass/草 之类）不进叶子池
  if (!m.leaf && !m.animal && !FEATURE.test(m.name) && METAL.test(`${m.name} ${m.c ? images.get(m.c).name : ''}`)) { m.act = 'solid'; m.why = '金属转纯色'; continue; }
  if (m.leaf && (m.alpha || !m.c)) { m.act = 'leaf'; continue; } // 带透明的叶片：形状靠 alpha 和各自 UV，不能换图，单列
  if (m.leaf) m.pool = 'leaf';                                      // 不透明绿篱、草坪、树皮叶团：进叶子池，全场共用少数几套
  const k = keyOf(m);
  if (!sets.has(k)) sets.set(k, { key: k, c: m.c, n: m.n, o: m.o, occ: m.occ, full: false, score: 0, mats: [], blocks: new Set() });
  const s = sets.get(k); s.mats.push(m); if (m.pool) s.pool = 'leaf';
  s.tiling = (s.tiling ?? true) && m.tiling && !m.keepColor; // 一个材质是图集就整套不许借、不许被借
  s.blocks.add(m.block); s.score += m.size * m.size * (FEATURE.test(`${m.name} ${m.c ? images.get(m.c).name : ''}`) ? 30 : 1);
  if (m.animal) s.animal = true; // 动物单列一池全留（孩子看的动物一只都不转纯色），不挤 60 套
  if (m.level === 'big') { s.full = true; s.n = s.n || m.n; s.o = s.o || m.o; s.occ = s.occ || m.occ; }
}
for (const s of sets.values()) if (s.c) await feat(s.c);
// 相近合并 1：法线同一张、图案相近 → 并进分高的那套
const list = [...sets.values()].sort((a, b) => b.score - a.score);
const alias = new Map();
for (let i = 0; i < list.length; i++) {
  const a = list[i]; if (alias.has(a.key) || !a.c) continue;
  for (let j = i + 1; j < list.length; j++) {
    const b = list[j]; if (alias.has(b.key) || !b.c || !a.n || a.n !== b.n || !a.tiling || !b.tiling) continue;
    if (dist(images.get(a.c), images.get(b.c)) < ALIAS_D) { alias.set(b.key, a.key); a.score += b.score; a.full = a.full || b.full; }
  }
  // 相近合并 1b：同一种材质的不同编号（Marble012/017/019、laminate_floor 两份等），按图名词干归一，借分高的那套
  for (let j = i + 1; j < list.length; j++) {
    const b = list[j]; if (alias.has(b.key) || !b.c || !a.tiling || !b.tiling || !!a.pool !== !!b.pool) continue;
    const sa = stem(images.get(a.c).name), sb = stem(images.get(b.c).name);
    if (sa.length >= 4 && sa === sb) { alias.set(b.key, a.key); a.score += b.score; a.full = a.full || b.full; }
  }
}
const rootsAll = list.filter((s) => !alias.has(s.key)).sort((a, b) => b.score - a.score);
const animalRoots = rootsAll.filter((s) => s.animal);
const roots = rootsAll.filter((s) => s.pool !== 'leaf' && !s.animal);
const leafRoots = rootsAll.filter((s) => s.pool === 'leaf' && !s.animal);
const kept = roots.slice(0, MAX);
const leafKept = leafRoots.slice(0, LEAFMAX);
// 相近合并 2：前 N 套以外的，找图案最近的留下套；够近就借，不够近转纯色。叶子池一律借最近的（颜色用系数补）
for (const [rest, pool, force] of [[roots.slice(MAX), kept, false], [leafRoots.slice(LEAFMAX), leafKept, true]]) {
  for (const s of rest) {
    let best = null, bd = 9;
    if (s.c && s.tiling) for (const k of pool) { if (!k.c || !k.tiling) continue; const d = dist(images.get(s.c), images.get(k.c)); if (d < bd) { bd = d; best = k; } }
    if (best && (force || bd < ALIAS_D)) { alias.set(s.key, best.key); best.score += s.score; best.full = best.full || s.full; } else alias.set(s.key, null);
  }
}
kept.push(...leafKept, ...animalRoots);
const finalKey = (k) => { let x = k; const seen = new Set(); while (alias.has(x) && !seen.has(x)) { seen.add(x); x = alias.get(x); if (x === null) return null; } return x; };

// 每个材质的去向
const plan = { contract: '数据约定-v2', made: new Date().toISOString(), params: { MAX, SMALL_M, MED_M, ALIAS_D }, sets: {}, materials: {}, leaf: {} };
for (const m of mats) {
  plan.materials[m.block] ||= {};
  if (m.act === 'solid') { plan.materials[m.block][m.name] = { act: 'solid', ...(m.why ? { why: m.why } : {}) }; continue; }
  if (m.act === 'leaf') {
    plan.materials[m.block][m.name] = { act: 'leaf', ...(m.animal ? { animal: true } : {}) };
    const k = m.c || m.n; plan.leaf[k] ||= { name: images.get(k).name, blocks: [] }; if (!plan.leaf[k].blocks.includes(m.block)) plan.leaf[k].blocks.push(m.block);
    continue;
  }
  const k0 = keyOf(m); const k = finalKey(k0);
  if (!k) { plan.materials[m.block][m.name] = { act: 'solid', why: '排在前 N 套以外，没有相近的' }; continue; }
  let tint = [1, 1, 1];
  if (m.c && sets.get(k).c && m.c !== sets.get(k).c) {
    const a = await feat(m.c), b = images.get(sets.get(k).c);
    tint = [0, 1, 2].map((i) => +Math.min(1, a.mean[i] / Math.max(1e-4, b.mean[i])).toFixed(4));
  }
  const level = m.level === 'big' ? 'full' : 'base';
  plan.materials[m.block][m.name] = { act: k === k0 ? 'keep' : 'alias', key: k, tint, level, ...(m.h21set ? { h21: true } : {}), ...(m.animal ? { animal: true } : {}) };
}
// 贴图库：留下的套写出原图
fs.mkdirSync(LIB, { recursive: true });
const extOf = (mime) => (mime === 'image/png' ? 'png' : mime === 'image/webp' ? 'webp' : 'jpg');
function libWrite(h) {
  if (!h) return null; const im = images.get(h); const f = path.join(LIB, `${h}.${extOf(im.mime)}`);
  if (!fs.existsSync(f)) { const { file, off, len } = im.src; const fd = fs.openSync(file, 'r'); const buf = Buffer.alloc(len); fs.readSync(fd, buf, 0, len, off); fs.closeSync(fd); fs.writeFileSync(f + '.part', buf); fs.renameSync(f + '.part', f); }
  return path.relative(path.join(G, '合装/压缩'), f);
}
for (const s of kept) {
  const usedFull = Object.values(plan.materials).some((bm) => Object.values(bm).some((v) => v.key === s.key && v.level === 'full'));
  plan.sets[s.key] = {
    name: images.get(s.key).name, full: usedFull, score: +s.score.toFixed(2),
    c: libWrite(s.c), n: usedFull ? libWrite(s.n) : null, o: usedFull ? libWrite(s.o) : null, occSameAsO: !s.occ || s.occ === s.o,
    blocks: [...new Set(Object.entries(plan.materials).filter(([, bm]) => Object.values(bm).some((v) => v.key === s.key)).map(([b]) => b))],
  };
}
const cnt = { keep: 0, alias: 0, solid: 0, leaf: 0 };
for (const bm of Object.values(plan.materials)) for (const v of Object.values(bm)) cnt[v.act]++;
plan.summary = {
  blocks: BLOCKS.length, materialsWithTex: mats.length, setsBefore: sets.size, setsAfterFamily: rootsAll.length, setsKept: kept.length - leafKept.length - animalRoots.length, animalSets: animalRoots.length, leafPoolKept: leafKept.length, leafPoolBefore: leafRoots.length,
  setsShared: kept.filter((s) => plan.sets[s.key].blocks.length > 1).length, leafSets: Object.keys(plan.leaf).length, ...cnt,
};
plan.animals = mats.filter((m) => m.animal).map((m) => ({ block: m.block, name: m.name, act: plan.materials[m.block][m.name].act, hasColorTex: !!m.c }));
plan.summary.animalMats = plan.animals.length;
plan.summary.animalSolid = plan.animals.filter((a) => a.act === 'solid').map((a) => `${a.block}:${a.name}`);
fs.writeFileSync(outPlan + '.part', JSON.stringify(plan, null, 1)); fs.renameSync(outPlan + '.part', outPlan);
console.log(JSON.stringify(plan.summary));

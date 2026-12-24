// 压缩管线 v2。
// 在「去重 → 清没用的 → 动画重采样 → 降档 → KTX2 → meshopt」前面加：
//   1. 材质替换表（渲染/材质替换表.json）：室内石砖、草坪调色、稀疏草簇不导出；
//   2. 按物体大小分级：小件转纯色（贴图平均色并进系数），中件只留底色，大件留整套（底色 + 法线 + ORM）；
//   3. 叶子、绿篱、草、带透明的贴图单列，ETC1S 用最高质量；手机档这类法线不降到 256；
//   4. 每张贴图按用到它的最大一级定边长。
// 保住：节点名、extras、EXT_mesh_gpu_instancing、TEXCOORD_1、骨骼和动画、KHR_lights_punctual 灯。
// 用法：node compress_glb2.mjs <输入.glb> <输出.glb> <desktop|mobile> [统计.json] [--block 块名] [--subst 材质替换表.json]
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, prune, resample, meshopt, weld, simplify } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder, MeshoptSimplifier } from 'meshoptimizer';
import { ktx2 } from 'ktx2-encoder/gltf-transform';
import sharp from 'sharp';

const argv = process.argv.slice(2);
const opt = (k) => { const i = argv.indexOf(k); if (i < 0) return undefined; const v = argv[i + 1]; argv.splice(i, 2); return v; };
const BLOCK = opt('--block') || '';
const SUBST = opt('--subst');
const SMALL_M = +(opt('--small') ?? 0.6);   // 最大边 < 这个数（米）：转纯色
const MED_M = +(opt('--med') ?? 2.0);       // 最大边 < 这个数：只留底色
const SIMP = opt('--simplify');              // 自动减面「保留比例,误差」，误差是网格半径的比例，如 0.5,0.001；不给就不减
const PLAN = opt('--plan');                  // 全场贴图规划（贴图规划.mjs 出）：各材质用贴图库哪一套、还是转纯色
const OUTDOOR = argv.includes('--outdoor'); if (OUTDOOR) argv.splice(argv.indexOf('--outdoor'), 1); // 室外片：贴图再降一档
const MESHOPT_LEVEL = opt('--meshopt') || 'medium';
const OVRP = opt('--ovr'); const OVRF = OVRP ? JSON.parse(fs.readFileSync(OVRP, 'utf8')) : {};   // 料参数：按料名定边长、指定料转纯色、并点、贴图坐标取整（检查的人试出来的，照抄 qa/R5/RAIN/压缩/试压工具/试压4.mjs）
const [inPath, outPath, tier = 'desktop', statPath] = argv;
if (!inPath || !outPath) { console.error('用法：node compress_glb2.mjs 输入.glb 输出.glb desktop|mobile [统计.json] [--block 块] [--subst 表.json] [--plan 规划.json] [--outdoor]'); process.exit(2); }
const MOB = tier === 'mobile';
// 各级边长：[底色, 法线/ORM]
const SZ0 = MOB
  ? { big: [512, 256], med: [256, 0], small: [0, 0], leafBig: [512, 512], leafMed: [256, 0], leafSmall: [128, 0] }
  : { big: [1024, 512], med: [512, 0], small: [0, 0], leafBig: [1024, 512], leafMed: [512, 0], leafSmall: [256, 0] };
const SZ1 = OUTDOOR ? Object.fromEntries(Object.entries(SZ0).map(([k, v]) => [k, v.map((x) => (x > 128 ? x / 2 : x))])) : SZ0;
const ACAP = +(opt('--animalcap') || 0);     // 这一包动物贴图边长上限（默认桌面 512、手机 256；超预算的包可再降）
const CAP = +(opt('--cap') || 0);            // 这一包所有贴图边长上限（超预算的包单独用，如 512）
const SZ2 = CAP ? Object.fromEntries(Object.entries(SZ1).map(([k, v]) => [k, v.map((x) => Math.min(x, CAP))])) : SZ1;
// 超预算的包自己压的三个旋钮（大面积底色不许压回 512）：
//   --medpx N   只留底色的中小件（最大边 < 2 m）底色边长，如 256；大件整套不动
//   --colorq N  KTX2 颜色贴图质量（默认 128）；--leafq N 叶子贴图质量（默认 255）
const MEDPX = +(opt('--medpx') || 0), COLORQ = +(opt('--colorq') || 128), LEAFQ = +(opt('--leafq') || 255);
const SZ3 = MEDPX ? { ...SZ2, med: SZ2.med.map((x) => (x ? Math.min(x, MEDPX) : x)), leafMed: SZ2.leafMed.map((x) => (x ? Math.min(x, MEDPX) : x)) } : SZ2;
//   --datapx N  法线、ORM 这类数据贴图边长上限（底色不动），如 256
const DATAPX = +(opt('--datapx') || 0);
const SZ = DATAPX ? Object.fromEntries(Object.entries(SZ3).map(([k, v]) => [k, [v[0], v[1] ? Math.min(v[1], DATAPX) : v[1]]])) : SZ3;
const LEAF = /leaf|leaves|foliage|hedge|fern|grass|petal|flower|plant|calathea|ivy|bush|shrub|绿篱|叶|草|花|藤/i;
// 很多小东西挤一张图的图集（花卡：25–40 种花一张图）：不按单朵花的大小归最小档，也不受室外减半管
const ATLAS = /花卡/; const ATLAS_PX = MOB ? 512 : 1024;
const KEEP_COLOR = /canvas|painting|picture|poster|book|label|sign|画|书|牌|字|海报|地图|map_/i; // 有图案，不能转纯色

sharp.concurrency(1);
const imageDecoder = async (buffer) => {
  const { data, info } = await sharp(buffer).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { data: new Uint8Array(data), width: info.width, height: info.height };
};

function stats(doc) {
  const root = doc.getRoot();
  const nodes = root.listNodes();
  const names = nodes.map((n) => n.getName());
  let extras = 0, inst = 0, uv1 = 0, prims = 0, lights = 0;
  for (const n of nodes) {
    if (Object.keys(n.getExtras() || {}).length) extras++;
    if (n.getExtension('EXT_mesh_gpu_instancing')) inst++;
    if (n.getExtension('KHR_lights_punctual')) lights++;
  }
  for (const m of root.listMeshes()) for (const p of m.listPrimitives()) { prims++; if (p.getAttribute('TEXCOORD_1')) uv1++; }
  const tex = root.listTextures();
  const texBytes = tex.reduce((s, t) => s + (t.getImage()?.byteLength || 0), 0);
  const baseImgs = new Set();
  for (const m of root.listMaterials()) { const t = m.getBaseColorTexture(); if (t) baseImgs.add(t); }
  return {
    nodes: nodes.length, names, extrasNodes: extras, instancedNodes: inst, prims, primsWithUV1: uv1,
    skins: root.listSkins().length, animations: root.listAnimations().length, lights,
    materials: root.listMaterials().length, textures: tex.length, textureMB: +(texBytes / 1e6).toFixed(3), sets: baseImgs.size,
  };
}

// 坏贴图引用（贴图没有图源）：读之前从材质上摘掉
function repairGlb(buf) {
  const jsonLen = buf.readUInt32LE(12);
  const json = JSON.parse(buf.subarray(20, 20 + jsonLen).toString('utf8'));
  const broken = new Set((json.textures || []).map((t, i) => [t, i]).filter(([t]) => t.source === undefined && !Object.values(t.extensions || {}).some((e) => e && e.source !== undefined)).map(([, i]) => i));
  const removed = [];
  const walk = (o, where) => {
    if (!o || typeof o !== 'object') return;
    for (const [k, v] of Object.entries(o)) {
      if (v && typeof v === 'object' && !Array.isArray(v) && typeof v.index === 'number' && /texture$/i.test(k) && broken.has(v.index)) { removed.push(`${where}/${k}`); delete o[k]; continue; }
      walk(v, `${where}/${k}`);
    }
  };
  (json.materials || []).forEach((m, i) => walk(m, m.name || `材质${i}`));
  if (!removed.length) return { buf, removed };
  let js = Buffer.from(JSON.stringify(json), 'utf8');
  js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 0x20)]);
  const rest = buf.subarray(20 + jsonLen);
  const head = Buffer.alloc(20);
  head.write('glTF', 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(20 + js.length + rest.length, 8);
  head.writeUInt32LE(js.length, 12); head.write('JSON', 16);
  return { buf: Buffer.concat([head, js, rest]), removed };
}

const hashOf = (t) => { const im = t.getImage(); return im ? crypto.createHash('sha1').update(im).digest('hex') : null; };
const imgName = (t) => (t?.getName() || t?.getURI() || '').replace(/\.(png|jpe?g|webp)$/i, '');
const srgb2lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
async function meanRGBA(img, linear) {
  const { data } = await sharp(img).resize(32, 32, { fit: 'fill' }).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const s = [0, 0, 0, 0]; const n = data.length / 4;
  for (let i = 0; i < data.length; i += 4) for (let k = 0; k < 4; k++) { const v = data[i + k] / 255; s[k] += (linear && k < 3) ? srgb2lin(v) : v; }
  return s.map((v) => v / n);
}

const t0 = Date.now();
await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const { buf: inBuf, removed: repaired } = repairGlb(fs.readFileSync(inPath));
if (repaired.length) console.log(`修了坏贴图引用 ${repaired.length} 处：${repaired.join('；')}`);
const doc = await io.readBinary(new Uint8Array(inBuf));
const root = doc.getRoot();
const before = stats(doc);
const extrasBefore = Object.fromEntries(root.listNodes().filter((n) => Object.keys(n.getExtras() || {}).length).map((n) => [n.getName(), JSON.stringify(n.getExtras())]));
const log = { subst: [], removedNodes: [], solid: [], baseOnly: [], full: [], leaf: [] };

// ---------- 1. 材质替换表 ----------
const subst = SUBST ? JSON.parse(fs.readFileSync(SUBST, 'utf8')) : { rules: [] };
let h24Rule = null;
const castle = SUBST ? path.resolve(path.dirname(SUBST), '..') : '';
const texNamesOf = (m) => [m.getBaseColorTexture(), m.getNormalTexture(), m.getMetallicRoughnessTexture(), m.getOcclusionTexture()].filter(Boolean).map(imgName);
const matMatch = (m, match) => (match.material_name_contains || []).some((s) => (m.getName() || '').includes(s))
  || texNamesOf(m).some((tn) => (match.texture_contains || []).some((s) => tn.includes(s)));
// 节点和图元的父子：材质 -> 用它的节点
const matNodes = new Map();
for (const n of root.listNodes()) { const me = n.getMesh(); if (!me) continue; for (const p of me.listPrimitives()) { const m = p.getMaterial(); if (!m) continue; if (!matNodes.has(m)) matNodes.set(m, new Set()); matNodes.get(m).add(n); } }
const inScope = (scope, n) => {
  if (!scope || scope.all) return true;
  const ex = n.getExtras() || {};
  if ((scope.blocks || []).includes(BLOCK) || (scope.blocks || []).includes(ex.module)) return true;
  const room = String(ex.room || ''); const label = String(ex.label_zh || '') + (n.getName() || '');
  return (scope.or_room_prefix || []).some((s) => room.startsWith(s)) || (scope.or_label_contains || []).some((s) => label.includes(s));
};
async function loadTex(file, name, mime) { const t = doc.createTexture(name).setImage(new Uint8Array(fs.readFileSync(file))).setMimeType(mime).setURI(''); return t; }
for (const rule of subst.rules || []) {
  if (rule.id === 'H21_室内石砖') {
    const mats = root.listMaterials().filter((m) => matMatch(m, rule.match));
    if (!mats.length) continue;
    // 块里已有 floor_tiles_06 一套就直接用它（少一套贴图），没有就从 assets 读
    const have = root.listMaterials().find((m) => !mats.includes(m) && /floor_tiles_06/.test(imgName(m.getBaseColorTexture())));
    let set;
    if (have) set = { c: have.getBaseColorTexture(), n: have.getNormalTexture(), o: have.getMetallicRoughnessTexture(), occ: have.getOcclusionTexture() };
    else {
      const d = path.join(castle, 'assets/textures/floor_tiles_06');
      const rough = await sharp(path.join(d, 'floor_tiles_06_rough.jpg')).greyscale().raw().toBuffer({ resolveWithObject: true });
      const ao = await sharp(path.join(d, 'floor_tiles_06_ao.jpg')).greyscale().resize(rough.info.width, rough.info.height).raw().toBuffer();
      const lo = Math.round(0.38 * 255); const W = rough.info.width, H = rough.info.height; const orm = Buffer.alloc(W * H * 3);
      for (let i = 0; i < W * H; i++) { orm[i * 3] = ao[i]; orm[i * 3 + 1] = Math.max(lo, rough.data[i]); orm[i * 3 + 2] = 0; }
      const ormPng = await sharp(orm, { raw: { width: W, height: H, channels: 3 } }).png().toBuffer();
      set = { c: await loadTex(path.join(d, 'floor_tiles_06_color.jpg'), 'floor_tiles_06_color', 'image/jpeg'),
              n: await loadTex(path.join(d, 'floor_tiles_06_normal_gl.jpg'), 'floor_tiles_06_normal_gl', 'image/jpeg'),
              o: doc.createTexture('floor_tiles_06_ao-floor_tiles_06_rough').setImage(new Uint8Array(ormPng)).setMimeType('image/png') };
      set.occ = set.o;
    }
    for (const m of mats) {
      const users = [...(matNodes.get(m) || [])];
      const hit = users.filter((n) => inScope(rule.scope, n));
      if (!hit.length) continue;
      let target = m;
      if (hit.length < users.length) { // 室外也在用：复制一份只给范围内的节点
        target = m.clone().setName(`${m.getName()}_室内石砖`);
        for (const n of hit) for (const p of n.getMesh().listPrimitives()) if (p.getMaterial() === m) p.setMaterial(target);
      }
      target.setBaseColorTexture(set.c).setNormalTexture(set.n).setMetallicRoughnessTexture(set.o).setOcclusionTexture(set.occ || null)
        .setBaseColorFactor([1, 1, 1, 1]).setRoughnessFactor(1).setMetallicFactor(0);
      log.subst.push(`H21 ${m.getName()}（${hit.length}/${users.length} 个节点）`);
    }
  } else if (rule.id === 'H24_草坪') {
    h24Rule = rule; // 放到规划换图之后再调色（换了贴图库的图也要调）
  }
}
async function grassAdjust(rule) {
  {
    const w = rule.web || {}; const sat = w['饱和度'] ?? 0.85; const dry = (w['枯黄混色'] || {}).颜色 || [0.36, 0.31, 0.15]; const mix = Math.min(0.12, (w['枯黄混色'] || {}).最多 ?? 0.2);
    const done = new Set();
    for (const m of root.listMaterials().filter((m) => matMatch(m, rule.match))) {
      const t = m.getBaseColorTexture();
      if (t && !done.has(t) && t.getImage() && t.getMimeType() !== 'image/ktx2') {
        // 网页没有噪声节点：整张降饱和 + 均匀混一点枯黄（shortcut：均匀混 ≤0.12，要成片枯黄得烘进大图或顶点色）
        const { data, info } = await sharp(t.getImage()).modulate({ saturation: sat }).removeAlpha().raw().toBuffer({ resolveWithObject: true });
        for (let i = 0; i < data.length; i += 3) for (let k = 0; k < 3; k++) data[i + k] = Math.round(data[i + k] * (1 - mix) + dry[k] * 255 * mix);
        t.setImage(new Uint8Array(await sharp(data, { raw: { width: info.width, height: info.height, channels: 3 } }).jpeg({ quality: 92 }).toBuffer())).setMimeType('image/jpeg');
        done.add(t);
      }
      log.subst.push(`草坪 ${m.getName()}`);
    }
  }
}
for (const rule of subst.rules || []) {
  if (rule.id === 'H24_稀疏草簇') {
    const mt = rule.match || {}; const maxM = mt['最大尺寸_m'] ?? 1.5;
    for (const n of root.listNodes()) {
      const nm = n.getName() || ''; const meshNm = n.getMesh()?.getName() || '';
      if (nm.includes('叶丛')) continue;
      if (!((mt.object_name_contains || []).some((s) => nm.includes(s)) || (mt.mesh_name_contains || []).some((s) => meshNm.includes(s)))) continue;
      if (!n.getMesh()) continue;
      const sc = n.getWorldMatrix(); const s = [0, 1, 2].map((c) => Math.hypot(sc[c * 4], sc[c * 4 + 1], sc[c * 4 + 2]));
      let size = 0; for (const p of n.getMesh().listPrimitives()) { const a = p.getAttribute('POSITION'); const lo = a.getMin([]), hi = a.getMax([]); size = Math.max(size, ...[0, 1, 2].map((k) => (hi[k] - lo[k]) * s[k])); }
      if (size > maxM) continue;
      if (Object.keys(n.getExtras() || {}).some((k) => k === 'anim')) continue; // 会动的不删
      log.removedNodes.push(nm); n.setMesh(null); // 保留节点（名字、extras 不丢），只摘掉网格
    }
  }
}

// ---------- 2. 按物体大小分级 ----------
const matSize = new Map();
for (const n of root.listNodes()) {
  const me = n.getMesh(); if (!me) continue;
  const W = n.getWorldMatrix(); const s = [0, 1, 2].map((c) => Math.hypot(W[c * 4], W[c * 4 + 1], W[c * 4 + 2]));
  for (const p of me.listPrimitives()) {
    const m = p.getMaterial(); const a = p.getAttribute('POSITION'); if (!m || !a) continue;
    const lo = a.getMin([]), hi = a.getMax([]);
    const size = Math.max(...[0, 1, 2].map((k) => (hi[k] - lo[k]) * s[k]));
    matSize.set(m, Math.max(matSize.get(m) || 0, size));
  }
}
const texNeed = new Map(); // 贴图 -> 要的边长
const need = (t, px) => { if (t) texNeed.set(t, Math.max(texNeed.get(t) || 0, px)); };
const leafTex = new Set();
const plan = PLAN ? JSON.parse(fs.readFileSync(PLAN, 'utf8')) : null;
const planDir = PLAN ? path.dirname(PLAN) : '';
const libCache = new Map();
const libTex = (rel, name) => {
  if (!rel) return null;
  if (!libCache.has(rel)) {
    const f = path.join(planDir, rel); const mime = /\.png$/i.test(f) ? 'image/png' : /\.webp$/i.test(f) ? 'image/webp' : 'image/jpeg';
    libCache.set(rel, doc.createTexture(name).setImage(new Uint8Array(fs.readFileSync(f))).setMimeType(mime));
  }
  return libCache.get(rel);
};
const planLog = { lib: 0, unplanned: [], own: [] };
// 换贴图库之前先认图的内容：同一张（指纹一样；手机件是缩过的，就缩到 32×32 比，平均差 ≤ 4/255）才准换，不一样就用件里自己的
const tinyCache = new Map();
const tiny = async (t) => { if (!tinyCache.has(t)) tinyCache.set(t, (await sharp(t.getImage()).resize(32, 32, { fit: 'fill' }).ensureAlpha().raw().toBuffer())); return tinyCache.get(t); };
const sameImg = async (a, b) => {
  if (!a || !b || !a.getImage() || !b.getImage()) return false;
  if (hashOf(a) === hashOf(b)) return true;
  const x = await tiny(a), y = await tiny(b); let d = 0; for (let i = 0; i < x.length; i++) d += Math.abs(x[i] - y[i]);
  return d / x.length <= 4;
};
const animalMats = new Set();
for (const m of root.listMaterials()) {
  let bc = m.getBaseColorTexture(); let nt = m.getNormalTexture(); let mr = m.getMetallicRoughnessTexture(); let oc = m.getOcclusionTexture(); const em = m.getEmissiveTexture();
  if (!bc && !nt && !mr && !oc && !em) continue;
  const size = matSize.get(m) ?? 0;
  const nm = `${m.getName()} ${texNamesOf(m).join(' ')}`;
  const leaf = m.getAlphaMode() !== 'OPAQUE' || LEAF.test(nm);
  const keepColor = KEEP_COLOR.test(nm);
  let lvl = size >= MED_M ? 'big' : size >= SMALL_M ? 'med' : 'small';
  if (lvl === 'small' && (leaf || keepColor) && bc) lvl = 'med';
  // 全场规划优先：转纯色、或换成贴图库里的那一套（加色调）
  // 分区包里一个包有好几块：按用这个材质的节点的 extras.module（或名字前缀）找块，找不到再全场按材质名找
  let pl = null;
  if (plan) {
    const mods = new Set();
    for (const n of matNodes.get(m) || []) { const md = (n.getExtras() || {}).module || (/^([A-Z][A-Z0-9]*(?:_[A-Z])?)_/.exec(n.getName() || '') || [])[1]; if (md) mods.add(md); }
    // Blender 重导出会给重名材质加 .001 之类后缀：原名查不到再去掉后缀查
    const nm0 = m.getName() || ''; const names = [nm0, nm0.replace(/\.\d{3}$/, '')].filter((x, i, a) => a.indexOf(x) === i);
    for (const nm of names) {
      for (const b of [BLOCK, ...mods]) { pl = plan.materials[b]?.[nm]; if (pl) break; }
      if (!pl && ![BLOCK, ...mods].some((b) => plan.materials[b])) for (const bm of Object.values(plan.materials)) { if (bm[nm]) { pl = bm[nm]; break; } } // 自己的块有规划，就不去别的块按名字找
      if (pl) break;
    }
  }
  if (plan && !pl) planLog.unplanned.push(m.getName());
  if (pl && pl.act === 'solid') lvl = 'small';
  else if (pl && (pl.act === 'keep' || pl.act === 'alias') && plan.sets[pl.key]) {
    const set = plan.sets[pl.key];
    lvl = pl.level === 'full' && set.full ? 'big' : 'med';
    const lc = libTex(set.c, set.name);
    const okC = pl.h21 || await sameImg(bc, lc);
    if (bc && !okC) planLog.own.push(m.getName());
    if (lc && okC) { m.setBaseColorTexture(lc); bc = lc; const f = m.getBaseColorFactor(); const t = pl.tint || [1, 1, 1]; m.setBaseColorFactor([f[0] * t[0], f[1] * t[1], f[2] * t[2], f[3]]); }
    if (lvl === 'big') {
      const ln = libTex(set.n, `${set.name}_n`), lo = libTex(set.o, `${set.name}_orm`);
      if (pl.h21 || await sameImg(nt, ln)) { m.setNormalTexture(ln); nt = ln; }
      if (pl.h21 || await sameImg(mr, lo)) {
        const was = mr; m.setMetallicRoughnessTexture(lo); mr = lo;
        if (oc && (pl.h21 || oc === was)) { const lOcc = set.occSameAsO ? lo : null; m.setOcclusionTexture(lOcc); oc = lOcc; }
      }
    }
    planLog.lib++;
  }
  let sz = leaf ? SZ[lvl === 'big' ? 'leafBig' : lvl === 'med' ? (size < SMALL_M ? 'leafSmall' : 'leafMed') : 'leafSmall'] : SZ[lvl];
  // 动物池：桌面边长 ≤512、手机 ≤256；记下动物用的贴图，统计动物池多下多少
  if (pl && pl.animal) { const cap = Math.min(MOB ? 256 : 512, ACAP || Infinity); sz = sz.map((x) => Math.min(x, cap)); animalMats.add(m); }
  const ov = Object.entries(OVRF.px || {}).find(([k]) => m.getName().includes(k)); if (ov && !(pl && pl.act === 'solid')) { sz = ov[1]; if (lvl === 'small') lvl = 'med'; if (sz[1] && nt) lvl = 'big'; }
  if ((OVRF.solid || []).includes(m.getName())) lvl = 'small'; // 检查试压：指定料转纯色
  if (bc && ATLAS.test(m.getName() || '')) { if (lvl === 'small') lvl = 'med'; sz = [ATLAS_PX, sz[1]]; }
  const tag = `${m.getName()}（${size.toFixed(2)} m）`;
  // 把要摘掉的贴图的平均值并进系数
  const foldMR = async () => {
    if (mr && mr.getImage()) { const a = await meanRGBA(mr.getImage(), false); m.setRoughnessFactor(m.getRoughnessFactor() * a[1]).setMetallicFactor(m.getMetallicFactor() * a[2]); }
    m.setMetallicRoughnessTexture(null).setOcclusionTexture(null).setNormalTexture(null);
  };
  if (lvl === 'small') {
    if (bc && bc.getImage()) { const a = await meanRGBA(bc.getImage(), true); const f = m.getBaseColorFactor(); m.setBaseColorFactor([f[0] * a[0], f[1] * a[1], f[2] * a[2], f[3]]); }
    if (em && em.getImage()) { const a = await meanRGBA(em.getImage(), true); const f = m.getEmissiveFactor(); m.setEmissiveFactor([f[0] * a[0], f[1] * a[1], f[2] * a[2]]); m.setEmissiveTexture(null); }
    m.setBaseColorTexture(null); await foldMR(); log.solid.push(tag);
  } else if (lvl === 'med' || !sz[1]) {
    need(bc, sz[0]); need(em, sz[0]); await foldMR(); (leaf ? log.leaf : log.baseOnly).push(tag);
    if (leaf && bc) leafTex.add(bc);
  } else {
    need(bc, sz[0]); need(em, sz[0]); need(nt, sz[1]); need(mr, sz[1]); need(oc, sz[1]);
    (leaf ? log.leaf : log.full).push(tag);
    if (leaf) { if (bc) leafTex.add(bc); if (nt) leafTex.add(nt); }
  }
}
if (h24Rule) await grassAdjust(h24Rule);
// 扩展里的贴图（透光、清漆等）按大件数据档
for (const t of root.listTextures()) if (!texNeed.has(t)) texNeed.set(t, SZ.big[1] || SZ.big[0]);

// 摘没人用的 UV：TEXCOORD_2 及以上（Blender 多出来的 UV 层）没有贴图读它就摘；没贴图的材质连 TEXCOORD_0 也摘。TEXCOORD_1 留给光照图。
let uvDropped = 0, uvZeroed = 0;
{
  const usedCh = (m) => { const s = new Set(); if (!m) return s; for (const k of ['BaseColor', 'Normal', 'MetallicRoughness', 'Occlusion', 'Emissive']) { if (m[`get${k}Texture`]()) s.add(m[`get${k}TextureInfo`]().getTexCoord()); } for (const e of m.listExtensions()) for (const ti of (e.listChildren?.() || [])) if (ti.getTexCoord) s.add(ti.getTexCoord()); return s; };
  for (const me of root.listMeshes()) for (const p of me.listPrimitives()) {
    const m = p.getMaterial(); const realExt = m && m.listExtensions().some((e) => (e.listChildren?.() || []).some((c) => c.propertyType === 'Texture')); const hasExtTex = m && (OVRF.extfix ? (realExt || (OVRF.keepuv || []).includes(m.getName())) : m.listExtensions().length > 0);
    const used = (OVRF.extfix && m && !realExt) ? new Set(['BaseColor', 'Normal', 'MetallicRoughness', 'Occlusion', 'Emissive'].filter((k) => m[`get${k}Texture`]()).map((k) => m[`get${k}TextureInfo`]().getTexCoord())) : usedCh(m);
    if (hasExtTex) continue;
    // glTF 要求 TEXCOORD_n 从 0 起连号：只从最高号往下摘，留到「光照 UV（1）或用到的最高号」为止
    const keepMax = Math.max(p.getAttribute('TEXCOORD_1') ? 1 : -1, ...used, -1);
    for (const sem of p.listSemantics()) {
      const mm = /^TEXCOORD_(\d+)$/.exec(sem); if (!mm) continue;
      if (+mm[1] > keepMax) { p.setAttribute(sem, null); uvDropped++; }
    }
    // 有光照 UV（TEXCOORD_1）时 TEXCOORD_0 按规矩不能摘；材质又不读它，就换成全 0（压缩后几乎不占字节）
    const uv0 = p.getAttribute('TEXCOORD_0');
    if (uv0 && keepMax >= 1 && !used.has(0) && p.getAttribute('TEXCOORD_1')) {
      const z = doc.createAccessor().setType('VEC2').setArray(new Float32Array(uv0.getCount() * 2)).setBuffer(root.listBuffers()[0]);
      p.setAttribute('TEXCOORD_0', z); uvZeroed++;
    }
  }
}
// 去重会把内容相同的贴图并成一张，留下的不一定是记了边长的那个对象：先按图片内容 hash 记边长和叶子标记，去重后按 hash 取
const needByHash = new Map(); const leafHash = new Set();
for (const [t, px] of texNeed) {
  if (!t.listParents().some((p) => p.propertyType === 'Material')) continue; // 已经没有材质用的（被贴图库换下的原图）不算
  const h = hashOf(t); if (h) needByHash.set(h, Math.max(needByHash.get(h) || 0, px));
}
for (const t of leafTex) { const h = hashOf(t); if (h) leafHash.add(h); }
await doc.transform(dedup(), prune({ keepLeaves: true, keepAttributes: true, keepIndices: true, keepSolidTextures: false, keepExtras: true }), resample());
if (OVRF.weld) await doc.transform(weld()); // 检查试压：去掉 UV 后把重复点并回来
let triBefore = 0, triAfter = 0;
const tris = () => root.listMeshes().reduce((s, me) => s + me.listPrimitives().reduce((a, p) => a + (p.getIndices() ? p.getIndices().getCount() : (p.getAttribute('POSITION')?.getCount() || 0)) / 3, 0), 0);
if (SIMP) {
  const [ratio, error] = SIMP.split(',').map(Number);
  await MeshoptSimplifier.ready;
  triBefore = tris();
  await doc.transform(weld(), simplify({ simplifier: MeshoptSimplifier, ratio, error, lockBorder: false }));
  triAfter = tris();
  console.log(`减面：三角 ${Math.round(triBefore)} → ${Math.round(triAfter)}`);
}

// ---------- 3. 按需降档（自己缩，不用 textureCompress 的统一边长） ----------
for (const t of root.listTextures()) {
  const img = t.getImage(); if (!img || t.getMimeType() === 'image/ktx2') continue;
  const th = hashOf(t);
  const px = needByHash.get(th) || texNeed.get(t) || SZ.big[1];
  const meta = await sharp(img).metadata();
  if (Math.max(meta.width, meta.height) > px) {
    const out = await sharp(img).resize(px, px, { fit: 'inside' }).png().toBuffer();
    t.setImage(new Uint8Array(out)).setMimeType('image/png');
  }
  if (leafTex.has(t) || leafHash.has(th)) t.setName(`LEAF__${t.getName()}`);
}

if (OVRF.uvround) { // 检查试压：平铺的贴图坐标（超出 0~1、只能存成小数的）取整到 1/R，压得更小
  const R = OVRF.uvround; const seen = new Set(); let cnt = 0;
  for (const me of root.listMeshes()) for (const p of me.listPrimitives()) for (const k of p.listSemantics()) {
    if (!/^TEXCOORD_/.test(k)) continue; const at = p.getAttribute(k); const x0 = at.getArray(); if (seen.has(at) || !(x0 instanceof Float32Array)) continue; seen.add(at);
    let lo = Infinity, hi = -Infinity; for (const v of x0) { if (v < lo) lo = v; if (v > hi) hi = v; } if (lo >= 0 && hi <= 1) continue;
    const x = x0.slice(); for (let i = 0; i < x.length; i++) x[i] = Math.round(x[i] * R) / R; at.setArray(x); cnt++;
  }
  console.log(`贴图坐标取整 1/${R}：${cnt} 份`);
}
const COLOR = /baseColor|emissive|diffuse|specularColor|sheenColor/i;
const NORMAL = /normal|clearcoatNormal/i;
const OTHER = /^(?!.*(baseColor|emissive|diffuse|specularColor|sheenColor|normal)).*/i;
const base = { isUASTC: false, compressionLevel: 2, generateMipmap: true, isKTX2File: true, imageDecoder };
await doc.transform(
  // 叶子、绿篱、草：先用最高质量编（已是 KTX2 的后面几步会跳过）
  ktx2({ ...base, qualityLevel: LEAFQ, isPerceptual: true, isSetKTX2SRGBTransferFunc: true, slots: COLOR, pattern: /^LEAF__/ }),
  ktx2({ ...base, qualityLevel: LEAFQ, isPerceptual: false, isNormalMap: true, isSetKTX2SRGBTransferFunc: false, slots: NORMAL, pattern: /^LEAF__/ }),
  ktx2({ ...base, qualityLevel: COLORQ, isPerceptual: true, isSetKTX2SRGBTransferFunc: true, slots: COLOR }),
  ktx2({ ...base, qualityLevel: 160, isPerceptual: false, isNormalMap: true, isSetKTX2SRGBTransferFunc: false, slots: NORMAL }),
  ktx2({ ...base, qualityLevel: 128, isPerceptual: false, isSetKTX2SRGBTransferFunc: false, slots: OTHER }),
  meshopt({ encoder: MeshoptEncoder, level: MESHOPT_LEVEL, quantizationVolume: 'scene' }),
);
for (const t of root.listTextures()) if (t.getName().startsWith('LEAF__')) t.setName(t.getName().slice(6));
// 去重会合并材质和贴图：按收尾时还在的动物材质重新取它们的贴图
const animalTexSet = new Set();
for (const m of root.listMaterials()) if (animalMats.has(m)) for (const t of [m.getBaseColorTexture(), m.getNormalTexture(), m.getMetallicRoughnessTexture(), m.getOcclusionTexture(), m.getEmissiveTexture()]) if (t) animalTexSet.add(t);
const liveTex = animalTexSet; const animalTex = animalTexSet;
const animalTexBytes = [...animalTex].reduce((s, t) => s + (t.getImage()?.byteLength || 0), 0);
const animalTexMaxPx = [...animalTex].reduce((s, t) => Math.max(s, ...(t.getSize() || [0, 0])), 0);

fs.mkdirSync(path.dirname(outPath), { recursive: true });
await io.write(outPath, doc);
// 读回核对
const back = await io.read(outPath);
const nb = stats(back);
const namesBack = new Set(nb.names);
const lostNames = before.names.filter((n) => n && !namesBack.has(n));
const extrasBack = Object.fromEntries(back.getRoot().listNodes().filter((n) => Object.keys(n.getExtras() || {}).length).map((n) => [n.getName(), JSON.stringify(n.getExtras())]));
const lostExtras = Object.keys(extrasBefore).filter((k) => extrasBack[k] !== extrasBefore[k]);
const nonKtx = back.getRoot().listTextures().filter((t) => t.getMimeType() !== 'image/ktx2').length;
const res = {
  in: inPath, out: outPath, tier, block: BLOCK,
  inMB: +(fs.statSync(inPath).size / 1e6).toFixed(2), outMB: +(fs.statSync(outPath).size / 1e6).toFixed(2),
  seconds: Math.round((Date.now() - t0) / 1000), peakRSSMB: Math.round(process.resourceUsage().maxRSS / 1024),
  before: { ...before, names: undefined }, after: { ...nb, names: undefined },
  repairedTextureRefs: repaired, simplify: SIMP || null, uvDropped, uvZeroed, outdoor: OUTDOOR, cap: CAP || null, medpx: MEDPX || null, datapx: DATAPX || null, colorq: COLORQ, leafq: LEAFQ, animalcap: ACAP || null, meshoptLevel: MESHOPT_LEVEL, ovr: OVRP || null, planLib: planLog.lib, ownImage: planLog.own, unplanned: planLog.unplanned, animalTex: [...animalTex].filter((t) => liveTex.has(t)).length, animalTexBytes, animalTexMaxPx, trisBefore: Math.round(triBefore), trisAfter: Math.round(triAfter),
  levels: { solid: log.solid.length, baseOnly: log.baseOnly.length, full: log.full.length, leaf: log.leaf.length }, levelDetail: log,
  check: {
    lostNodeNames: lostNames.length, lostNodeNamesSample: lostNames.slice(0, 10),
    lostOrChangedExtras: lostExtras.length, lostExtrasSample: lostExtras.slice(0, 10),
    nonKtx2Textures: nonKtx,
    uv1Kept: nb.primsWithUV1 >= before.primsWithUV1 - 0 ? '是' : `否（前 ${before.primsWithUV1}，后 ${nb.primsWithUV1}）`,
    instancingKept: nb.instancedNodes === before.instancedNodes ? '是' : `否（前 ${before.instancedNodes}，后 ${nb.instancedNodes}）`,
    skinsAnimsKept: nb.skins === before.skins && nb.animations === before.animations ? '是' : `否（骨骼 ${before.skins}→${nb.skins}，动画 ${before.animations}→${nb.animations}）`,
    lightsKept: nb.lights === before.lights ? '是' : `否（${before.lights}→${nb.lights}）`,
  },
};
if (statPath) { fs.mkdirSync(path.dirname(statPath), { recursive: true }); fs.writeFileSync(statPath, JSON.stringify(res, null, 1)); }
console.log(`${path.basename(inPath)} [${tier}] ${res.inMB} → ${res.outMB} MB；贴图 ${before.textures} 张 ${before.textureMB} MB → ${nb.textures} 张 ${nb.textureMB} MB，底色套 ${before.sets} → ${nb.sets}；纯色 ${log.solid.length}、只底色 ${log.baseOnly.length}、整套 ${log.full.length}、叶子 ${log.leaf.length}；替换 ${log.subst.length}、摘草簇 ${log.removedNodes.length}；${res.seconds} s，峰值 ${res.peakRSSMB} MB；丢名 ${lostNames.length}，丢 extras ${lostExtras.length}，非 KTX2 ${nonKtx}，UV1 ${res.check.uv1Kept}，实例 ${res.check.instancingKept}，骨骼动画 ${res.check.skinsAnimsKept}，灯 ${res.check.lightsKept}`);
if (lostNames.length || lostExtras.length) process.exit(3);

// 构建后检查第二步（npm run build 的 postbuild，跟在 check_dist.py 后面）：洋红读回检查，每次构建都跑。
// 扫 dist 里 scene.json 指着的每个 glb：
//   1. 底色贴图整张接近洋红：用 three 自带的 Basis 转码器（public/libs/basis）在 node 里解开 KTX2 最小一级 mip，读像素；
//   2. 看得见的材质底色就是洋红、又没贴图（导出时的占位色）。
// 「看得见」= 不在 extras role=collider 的节点下（网页会把显示包里的碰撞代理件藏起来，见 viewer/packages.js）。
// 有一条就退 1，构建算失败。显示包里混着碰撞代理件只报数，不算失败（网页已兜底）。
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DIST = path.resolve(process.env.CASTLE_DIST || path.join(WEB, 'dist')); // CASTLE_DIST：构建到别处时给绝对路径
const MAG = (r, g, b) => r > 190 && b > 190 && g < 70;
// --self-test：不藏碰撞代理件（应当报出那几个洋红材质），并打印几张贴图解出的平均色，证明检查真能看见颜色
const SELF = process.argv.includes('--self-test');

// ---------- 载入 Basis 转码器（three 的 worker 用的同一份） ----------
async function loadBasis() {
  const js = path.join(DIST, 'libs/basis/basis_transcoder.js');
  const src = fs.readFileSync(js, 'utf8');
  const mod = { exports: {} };
  new Function('module', 'exports', 'require', '__filename', '__dirname', src)(mod, mod.exports, createRequire(js), js, path.dirname(js));
  const M = await mod.exports({ wasmBinary: fs.readFileSync(path.join(DIST, 'libs/basis/basis_transcoder.wasm')) });
  M.initializeBasis();
  return M;
}

/** 解开 KTX2 最小一级，返回洋红占比和平均色 */
function ktx2Sample(M, bytes) {
  const f = new M.KTX2File(new Uint8Array(bytes));
  try {
    if (!f.isValid()) return null;
    const lv = Math.max(0, f.getLevels() - 3); // 倒数第三级：一般 4×4 到 16×16，够看整张颜色
    if (!f.startTranscoding()) return null;
    const RGBA32 = 13;
    const n = f.getImageTranscodedSizeInBytes(lv, 0, 0, RGBA32);
    const dst = new Uint8Array(n);
    if (!f.transcodeImage(dst, lv, 0, 0, RGBA32, 0, -1, -1)) return null;
    let mag = 0; const avg = [0, 0, 0], px = n / 4;
    for (let i = 0; i < n; i += 4) { if (MAG(dst[i], dst[i + 1], dst[i + 2])) mag++; avg[0] += dst[i] / px; avg[1] += dst[i + 1] / px; avg[2] += dst[i + 2] / px; }
    return { frac: mag / px, avg: avg.map(Math.round) };
  } finally { f.close(); f.delete(); }
}

function readGlb(p) {
  const b = fs.readFileSync(p);
  const jl = b.readUInt32LE(12);
  const json = JSON.parse(b.subarray(20, 20 + jl).toString('utf8'));
  let bin = null;
  const o = 20 + jl;
  if (o + 8 <= b.length) { const bl = b.readUInt32LE(o); bin = b.subarray(o + 8, o + 8 + bl); }
  return { json, bin };
}

const M = await loadBasis();
const scene = JSON.parse(fs.readFileSync(path.join(DIST, 'data/scene.json'), 'utf8'));
const files = [];
for (const p of scene.packages || []) for (const [t, f] of Object.entries(p.files || {})) if (f.endsWith('.glb')) files.push({ pkg: p.id, kind: p.kind, tier: t, file: f });
const seen = new Map(); // 贴图（路径或包内序号）→ 结果
const bad = [], colorBad = [], colliders = [];
let maps = 0;
for (const { pkg, kind, tier, file } of files) {
  const gp = path.join(DIST, file);
  if (!fs.existsSync(gp)) continue;
  const { json, bin } = readGlb(gp);
  const nodes = json.nodes || [];
  const parent = new Array(nodes.length).fill(-1);
  nodes.forEach((n, i) => (n.children || []).forEach((c) => { parent[c] = i; }));
  const hidden = (i) => { for (let q = i; q >= 0; q = parent[q]) if (nodes[q]?.extras?.role === 'collider') return true; return false; };
  const used = new Set(); let colN = 0;
  nodes.forEach((n, i) => {
    if (n.mesh === undefined) return;
    if (kind !== 'col' && hidden(i) && !SELF) { colN++; return; }
    for (const pr of json.meshes[n.mesh].primitives || []) if (pr.material !== undefined) used.add(pr.material);
  });
  if (colN && tier !== 'm') colliders.push(`${pkg}:${colN}`);
  for (const mi of used) {
    const m = json.materials[mi] || {}, pbr = m.pbrMetallicRoughness || {};
    const f = pbr.baseColorFactor || [1, 1, 1, 1];
    const bt = pbr.baseColorTexture;
    if (!bt) { if (MAG(f[0] * 255, f[1] * 255, f[2] * 255)) colorBad.push(`${pkg}.${tier}:${m.name}`); continue; }
    const tex = json.textures?.[bt.index] || {};
    const src = tex.extensions?.KHR_texture_basisu?.source ?? tex.source;
    const img = json.images?.[src];
    if (!img) continue;
    let key, bytes;
    if (img.uri) { key = path.normalize(path.join(path.dirname(gp), decodeURIComponent(img.uri))); }
    else if (img.bufferView !== undefined && bin) { key = `${file}#${img.bufferView}`; }
    if (!key) continue;
    let s = seen.get(key);
    if (s === undefined) {
      if (img.uri) bytes = fs.existsSync(key) ? fs.readFileSync(key) : null;
      else { const bv = json.bufferViews[img.bufferView]; bytes = bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength); }
      s = bytes && (img.mimeType === 'image/ktx2' || /\.ktx2$/i.test(img.uri || '')) ? ktx2Sample(M, bytes) : null;
      seen.set(key, s); maps++;
      if (SELF && maps <= 4 && s) console.log(`  自检：${m.name} 平均色 ${s.avg.join(',')}，洋红占比 ${s.frac.toFixed(2)}`);
    }
    if (!s) continue;
    // 底色 = 贴图 × 系数
    const a = s.avg.map((x, k) => x * f[k]);
    if (s.frac >= 0.85 || MAG(a[0], a[1], a[2])) bad.push(`${pkg}.${tier}:${m.name}（${Math.round(s.frac * 100)}%）`);
  }
}
console.log(`[洋红] 扫 ${files.length} 个模型文件、${maps} 张底色贴图：贴图接近洋红 ${bad.length} 处，看得见的材质底色是洋红 ${colorBad.length} 处` + (colliders.length ? `；显示包里藏起来的碰撞代理件 ${colliders.join('、')}` : ''));
if (bad.length || colorBad.length) {
  for (const x of [...bad, ...colorBad].slice(0, 30)) console.log('  -', x);
  console.log('[洋红] 不过');
  process.exit(1);
}
console.log('[洋红] 过');

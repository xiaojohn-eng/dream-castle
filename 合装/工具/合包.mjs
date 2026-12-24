// 拼装第二步：把各块切出来的同一个包合成一个 glb（不压缩，压缩归后一步）。
// 用法：nice -n 10 node 合包.mjs <d|m> <包id>...   （包id 写 all 就合 合装/分区/块件/ 下全部）
// 输入：合装/分区/块件/<包id>/<块>.<d|m>.glb   输出：合装/导出/<包id>.<d|m>.glb，统计 合装/导出/统计/<包id>.<d|m>.json
// 合法：mergeDocuments 逐块并进第一块 → 场景并成一个 → unpartition → dedup（同内容的材质、贴图、访问器并掉）→ weld → prune。
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { mergeDocuments, unpartition, dedup, weld, prune } from '@gltf-transform/functions';

const ROOT = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, ''));
const PIECES = path.join(ROOT, '合装/分区/块件');
const OUTD = path.join(ROOT, '合装/导出');
const [tier, ...want] = process.argv.slice(2);
if (!['d', 'm'].includes(tier) || !want.length) { console.error('用法：node 合包.mjs <d|m> <包id>...|all'); process.exit(2); }
const ids = want[0] === 'all' ? fs.readdirSync(PIECES).filter(d => fs.statSync(path.join(PIECES, d)).isDirectory()).sort() : want;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
// 第三版：按进程峰值内存判（resourceUsage().maxRSS，单位 KB），超 1.5 GB 才算超；读完、写前主动回收（node 要带 --expose-gc）
const peak = () => process.resourceUsage().maxRSS / 2 ** 20;
const gc = () => { if (global.gc) global.gc(); };
const guard = tag => { const r = peak(); if (r > 1.5) { console.error(`峰值内存 ${r.toFixed(2)} GiB 超 1.5，停在`, tag); process.exit(3); } return r; };
fs.mkdirSync(path.join(OUTD, '统计'), { recursive: true });
fs.mkdirSync(path.join(OUTD, '动画'), { recursive: true });

// ---------- 约定 v2 第四节：extras 统一写法 ----------
const KEEP = new Set(['anim', 'species', 'role', 'web_role', 'label_zh', 'room', 'level', 'module']);
const KID_HINGE = [21.754, 3.994]; // 改动
function normExtras(n) {
  const e0 = n.getExtras() || {}; if (!Object.keys(e0).length) return null;
  const e = {}; const name = n.getName();
  for (const [k, v0] of Object.entries(e0)) {
    let v = v0;
    if (typeof v === 'string' && /^\s*[[{]/.test(v)) { try { v = JSON.parse(v); } catch { /* 留原样 */ } }
    e[KEEP.has(k) || k.startsWith('x_') ? k : 'x_' + k] = v;
  }
  // 门（4.2）
  if (['door', 'gate', 'gate_leaf'].includes(e.anim)) {
    if (e.anim !== 'door') { e.x_kind = e.anim; e.anim = 'door'; }
    if (e.x_hinge_axis === undefined) e.x_hinge_axis = 'z';
    if (e.x_open_deg_signed !== undefined) { e.x_open_deg = e.x_open_deg_signed; delete e.x_open_deg_signed; }
    const txt = [e.x_opens_zh, e.x_opens, e.x_open_dir, e.x_open_note].filter(t => typeof t === 'string');
    if (txt.length) e.x_opens_zh = txt.join('；');
    delete e.x_opens; delete e.x_open_note; if (typeof e.x_open_dir === 'string') delete e.x_open_dir;
    e.x_move = e.x_move || (/滑门|推拉/.test(name) ? 'slide' : 'swing');
    if (/博古架_暗门/.test(name)) e.x_hinge = KID_HINGE;
    else if (typeof e.x_hinge === 'string') {
      const m = e.x_hinge.match(/-?\d+(\.\d+)?/g);
      if (m && m.length >= 2) { e.x_hinge_note_zh = e.x_hinge; e.x_hinge = [+m[0], +m[1]]; }
      else { e.x_hinge_note_zh = e.x_hinge; delete e.x_hinge; }
    }
    if (/人行小门/.test(name) && e.x_open_deg === undefined) { e.x_open_deg = 90; e.x_opens_zh = e.x_opens_zh || '往院内（合装按约定 v2 补的 90°）'; }
    if (/矮栅门_门扇/.test(name) && e.x_open_deg === undefined) e.x_open_deg = /门扇2/.test(name) ? -90 : 90;
    if (e.x_move === 'slide' && e.x_slide_dist === undefined) {
      const m = n.getMesh(); let w = 0, ax = 'x';
      if (m) for (const p of m.listPrimitives()) { const A = p.getAttribute('POSITION'); if (!A) continue; const mn = A.getMin([]), mx = A.getMax([]); const wx = mx[0] - mn[0], wz = mx[2] - mn[2]; if (Math.max(wx, wz) > w) { w = Math.max(wx, wz); ax = wx >= wz ? 'x' : 'y'; } }
      e.x_slide_dir = ax; e.x_slide_dist = +(0.95 * w).toFixed(3); e.x_slide_note_zh = '合装按门宽 0.95 补的，往本地正向滑，方向没核';
    }
  }
  // 鱼（4.3）
  if (e.anim === 'fish') {
    if (typeof e.x_swim_box === 'string') { const b = e.x_swim_box.split(',').map(Number); e.x_swim_poly = [[b[0], b[1]], [b[3], b[1]], [b[3], b[4]], [b[0], b[4]]]; e.x_swim_z = [b[2], b[5]]; delete e.x_swim_box; }
    if (e.x_swim_range && !e.x_swim_poly) { e.x_swim_poly = e.x_swim_range; delete e.x_swim_range; }
  }
  if (e.x_species && !e.species) { e.species = e.x_species; delete e.x_species; }
  n.setExtras(e);
  return e;
}
// 竖着的花丛、枝叶插片，法线是做件人有意全朝天的（受光匀）。但网页画双面件的背面会把法线翻朝地，那一面就发黑。
// 这种图元改成单面料、正反各一份三角：点和贴图不加，只多一份倒着的索引，两面法线都还朝天。
function cardsBothSides(root) {
  const one = new Map(), done = new Set(), hit = [];
  for (const n of root.listNodes()) {
    const m = n.getMesh(); if (!m) continue; const W = n.getWorldMatrix();
    for (const p of m.listPrimitives()) {
      const M = p.getMaterial(), N = p.getAttribute('NORMAL'), P = p.getAttribute('POSITION'), I = p.getIndices();
      if (done.has(p) || p.getMode() !== 4 || !M || !M.getDoubleSided() || M.getAlphaMode() !== 'MASK' || !N || !I) continue;
      const v = [[], [], []], q = []; let up = 0, side = 0, all = 0;
      for (let i = 0; i < N.getCount(); i++) { N.getElement(i, q); const x = [0, 1, 2].map(k => W[k] * q[0] + W[4 + k] * q[1] + W[8 + k] * q[2]); if (x[1] / (Math.hypot(...x) || 1) > 0.7) up++; }
      if (up < 0.95 * N.getCount()) continue;
      for (let i = 0; i + 2 < I.getCount(); i += 3) {
        for (let k = 0; k < 3; k++) { P.getElement(I.getScalar(i + k), q); v[k] = [0, 1, 2].map(c => W[c] * q[0] + W[4 + c] * q[1] + W[8 + c] * q[2]); }
        const a = v[1].map((x, c) => x - v[0][c]), b = v[2].map((x, c) => x - v[0][c]); const g = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; const s = Math.hypot(...g);
        all += s; if (Math.abs(g[1]) < 0.7 * s) side += s;
      }
      if (side < 0.5 * all) continue;                                   // 平铺的花地不用管
      const A = I.getArray(), L = A.length, B = new A.constructor(L * 2); B.set(A);
      for (let i = 0; i + 2 < L; i += 3) { B[L + i] = A[i]; B[L + i + 1] = A[i + 2]; B[L + i + 2] = A[i + 1]; }
      p.setIndices(I.clone().setArray(B)); if (!one.has(M)) one.set(M, M.clone().setDoubleSided(false)); p.setMaterial(one.get(M)); done.add(p); hit.push([n.getName(), M.getName(), L / 3]);
    }
  }
  return hit;
}
let bad = 0;
for (const id of ids) {
  const dir = path.join(PIECES, id);
  if (!fs.existsSync(dir)) { console.error('没有块件：', id); bad++; continue; }
  // 最大的块件当底，小的并进来（mergeDocuments 会把并进来的那份整份拷一遍）
  const files = fs.readdirSync(dir).filter(f => f.endsWith(`.${tier}.glb`)).sort((a, b) => fs.statSync(path.join(dir, b)).size - fs.statSync(path.join(dir, a)).size || a.localeCompare(b));
  if (!files.length) { console.error('没有这一档的块件：', id, tier); bad++; continue; }
  const doc = await io.read(path.join(dir, files[0])); gc();
  for (const f of files.slice(1)) { mergeDocuments(doc, await io.read(path.join(dir, f))); gc(); }
  const root = doc.getRoot();
  const scenes = root.listScenes(); const s0 = scenes[0];
  for (const s of scenes.slice(1)) { for (const ch of s.listChildren()) s0.addChild(ch); s.dispose(); }
  root.setDefaultScene(s0); s0.setName(id);
  root.getAsset().generator = '合装 合包.mjs（glTF-Transform 4.5）';
  await doc.transform(unpartition(), dedup(), weld(), prune({ keepLeaves: true, keepAttributes: true, keepSolidTextures: true }));
  const cards = id.startsWith('col_') ? [] : cardsBothSides(root);
  if (cards.length) console.log(`${id}.${tier} 插片改成两面都亮：${cards.length} 件，多 ${cards.reduce((s, c) => s + c[2], 0)} 面，料 ${[...new Set(cards.map(c => c[1]))].join('、')}`);
  await doc.transform(prune({ keepLeaves: true, keepAttributes: true, keepSolidTextures: true }));
  const animList = [];
  for (const n of root.listNodes()) {
    const e = normExtras(n);
    if (e && e.anim) { const W = n.getWorldMatrix(); animList.push({ node: n.getName(), package: id, pos: [+W[12].toFixed(3), +(-W[14]).toFixed(3), +W[13].toFixed(3)], ...e }); }
  }
  fs.writeFileSync(path.join(OUTD, '动画', `${id}.${tier}.json`), JSON.stringify(animList, null, 0));
  let tris = 0, meshNodes = 0, inst = 0, anim = 0, lights = 0;
  for (const n of root.listNodes()) {
    if (n.getExtension('KHR_lights_punctual')) lights++;
    if ((n.getExtras() || {}).anim) anim++;
    const m = n.getMesh(); if (!m) continue; meshNodes++;
    const ex = n.getExtension('EXT_mesh_gpu_instancing'); let k = 1;
    if (ex) { const s = ex.listSemantics()[0]; k = s ? ex.getAttribute(s).getCount() : 1; inst += k; }
    for (const p of m.listPrimitives()) tris += k * ((p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3);
  }
  // 闸（那次贴图丢了）：显示包里不许有 extras.role=collider 的碰撞代理件（只该在碰撞版 col_*），有就不写、退非 0
  if (!id.startsWith('col_')) {
    const col = root.listNodes().filter(n => (n.getExtras() || {}).role === 'collider').map(n => n.getName());
    if (col.length) { console.error(`${id}.${tier} 显示包里有碰撞件 ${col.length} 个，不写：`, col.slice(0, 6).join('、')); bad++; continue; }
  }
  const out = path.join(OUTD, `${id}.${tier}.glb`);
  const nMat = root.listMaterials().length, nTex = root.listTextures().length, nAnim = root.listAnimations().length;
  gc();
  await io.write(out + '.tmp.glb', doc); fs.renameSync(out + '.tmp.glb', out); fs.chmodSync(out, 0o644);
  // 第二版：大小、gzip、sha 改成流式算，不再整份读进内存（out_s 桌面档三块合起来 330 MB，第一版峰值超 1.45 GB）
  const [gz, sha] = await new Promise((res, rej) => {
    let n = 0; const h = crypto.createHash('sha256'); const z = zlib.createGzip({ level: 9 });
    z.on('data', c => { n += c.length; }); z.on('end', () => res([n, h.digest('hex').slice(0, 8)])); z.on('error', rej);
    const s = fs.createReadStream(out); s.on('data', c => h.update(c)); s.on('error', rej); s.pipe(z);
  });
  const st = {
    包: id, 档: tier, 块: files.map(f => f.split('.')[0]), 文件: path.relative(ROOT, out),
    字节: fs.statSync(out).size, gzip9字节: gz, sha8: sha,
    三角: Math.round(tris), 网格节点: meshNodes, 实例: inst, 材质: nMat, 贴图: nTex,
    带anim节点: anim, 灯: lights, 动画: nAnim,
  };
  fs.writeFileSync(path.join(OUTD, '统计', `${id}.${tier}.json`), JSON.stringify(st, null, 1));
  console.log(`${id}.${tier}`, '块', st.块.join('+'), '三角', st.三角, '字节', st.字节, 'gzip', st.gzip9字节, '贴图', st.贴图, '内存', guard(id).toFixed(2));
}
process.exit(bad ? 1 : 0);

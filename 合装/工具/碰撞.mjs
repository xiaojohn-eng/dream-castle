// 合装：碰撞版 col_out、col_F1、col_F2、col_RF（数据约定 v2 第二节）。只有位置，没有材质，一档。
// 用法：nice -n 10 node 碰撞.mjs
// 料：
//  - 外壳：blender/out/SHELL_A-碰撞.glb、SHELL_B-碰撞.glb 的三角，按三角中心高度分层（<4.77 一层，<9.15 二层，其余屋顶层）；
//    一层那份同时放进 col_out（从外面走也撞得到城堡）。
//  - 室内块（含 ATR 自带的碰撞件）：合装/检查/glb物体.json 里的世界包围盒，离本层楼面高 ≥0.3、底 ≤ 楼面 + 1.2、
//    不是地面、吊顶、墙饰面、地毯、窗帘、灯、画的件，做成盒子放进那一层。
//    大件用 盒子.mjs 记的「片」，一片一片放，不用整块外框（不然并料大件会把整间房、门洞堵死）；
//  - 合装/工具/补地面.json：脚下该有面、件又没高过楼面的地方（雨林玻璃地板），照单子加一片地面；
//  - 室外块（SITE_A/B/C、ZOO、PLAY、FTN）：同样做盒子放进 col_out；树只留 0.5 m 见方、3 m 高的树干盒；
//    水面（泳池、喷泉、锦鲤池、鱼缸、浅池）做成水面往上 1 m 的挡盒。
// 输出：合装/导出/col_<区>.glb（不带档），统计 合装/导出/统计/col_<区>.json
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import { NodeIO, Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';

const ROOT = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, ''));
const OUTD = path.join(ROOT, '合装/导出');
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const FLOOR = { F1: 0.15, F2: 4.95, RF: 10.35 };
const levelOf = z => (z < 4.77 ? 'F1' : z < 9.15 ? 'F2' : 'RF');
const INSIDE = new Set(['F1A', 'F1B', 'F1C', 'F2L', 'F2RA', 'F2RB', 'KID', 'ATR', 'RAIN', 'ROOF']);
const OUTSIDE = new Set(['SITE_A', 'SITE_B', 'SITE_C', 'ZOO', 'PLAY', 'FTN']);
const SKIP = /地面|吊顶|墙饰面|踢脚|饰面|顶棚|地毯|rug|窗帘|纱|帘|幔|灯|lamp|Lamp|light|画|相框|镜|砖缝|拼花|草地|草坪|路|铺装|砾石|碎石|木屑|垫草|花|叶|草丛|grass|flower|leaf|leaves|蝴蝶|萤火|鸟|鱼|水花|涟漪|水柱|喷水|雾|气球|彩旗/;
const TREE = /树|tree|Tree|oak|birch|ash|apple|pear/;
const WATER = /POOL_WATER|FOUNTAIN_BASIN_WATER|KOI_WATER|FISHPOOL_WATER|TOUCH_WATER|泳池水面/;

// 每区：位置数组（glTF 坐标，Y 朝上）
const zones = { col_out: [], col_F1: [], col_F2: [], col_RF: [] };
const cnt = { col_out: {}, col_F1: {}, col_F2: {}, col_RF: {} };
const add = (z, src, n = 1) => { cnt[z][src] = (cnt[z][src] || 0) + n; };
// 项目坐标盒子 → 12 个三角
function box(zone, x0, y0, z0, x1, y1, z1, src) {
  const P = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]].map(([x, y, z]) => [x, z, -y]);
  const F = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]];
  for (const f of F) for (const k of f) zones[zone].push(...P[k]);
  add(zone, src);
}

// ---------- 外壳碰撞 ----------
for (const f of ['SHELL_A-碰撞.glb', 'SHELL_B-碰撞.glb']) {
  const doc = await io.read(path.join(ROOT, 'blender/out', f));
  for (const n of doc.getRoot().listNodes()) {
    const m = n.getMesh(); if (!m) continue;
    const W = n.getWorldMatrix();
    for (const p of m.listPrimitives()) {
      const A = p.getAttribute('POSITION'); const I = p.getIndices();
      const ind = I ? Array.from(I.getArray()) : [...Array(A.getCount()).keys()];
      const V = []; for (let k = 0; k < A.getCount(); k++) { const v = A.getElement(k, []); V.push([W[0] * v[0] + W[4] * v[1] + W[8] * v[2] + W[12], W[1] * v[0] + W[5] * v[1] + W[9] * v[2] + W[13], W[2] * v[0] + W[6] * v[1] + W[10] * v[2] + W[14]]); }
      for (let t = 0; t + 2 < ind.length; t += 3) {
        const a = V[ind[t]], b = V[ind[t + 1]], c = V[ind[t + 2]];
        const zc = (a[1] + b[1] + c[1]) / 3;
        const lv = levelOf(zc);
        const tgt = ['col_' + lv]; if (lv === 'F1') tgt.push('col_out');
        for (const z of tgt) { zones[z].push(...a, ...b, ...c); add(z, f.replace('.glb', ''), 1); }
      }
    }
  }
}

// ---------- ATR 自带的碰撞件（extras.role=collider）----------
// 那次贴图丢了后这 27 件不进显示包（分区.mjs 拦下、合包.mjs 有闸），件包围盒里也就没有它们了；
// 这里直接从原块 ATR.glb 取原网格三角，按三角中心高度放进那一层（一层同时进 col_out），比包围盒贴合。
{
  const doc = await io.read(path.join(ROOT, 'blender/out', 'ATR.glb'));
  let nCol = 0;
  for (const n of doc.getRoot().listNodes()) {
    if ((n.getExtras() || {}).role !== 'collider') continue;
    const m = n.getMesh(); if (!m) continue; nCol++;
    const W = n.getWorldMatrix();
    for (const p of m.listPrimitives()) {
      const A = p.getAttribute('POSITION'); const I = p.getIndices();
      const ind = I ? Array.from(I.getArray()) : [...Array(A.getCount()).keys()];
      const V = []; for (let k = 0; k < A.getCount(); k++) { const v = A.getElement(k, []); V.push([W[0] * v[0] + W[4] * v[1] + W[8] * v[2] + W[12], W[1] * v[0] + W[5] * v[1] + W[9] * v[2] + W[13], W[2] * v[0] + W[6] * v[1] + W[10] * v[2] + W[14]]); }
      for (let t = 0; t + 2 < ind.length; t += 3) {
        const a = V[ind[t]], b = V[ind[t + 1]], c = V[ind[t + 2]];
        const lv = levelOf((a[1] + b[1] + c[1]) / 3);
        const tgt = ['col_' + lv]; if (lv === 'F1') tgt.push('col_out');
        for (const z of tgt) { zones[z].push(...a, ...b, ...c); add(z, 'ATR·碰撞件三角', 1); }
      }
    }
  }
  console.log('ATR 碰撞件', nCol, '件');
  doc.dispose && doc.dispose();
}

// ---------- 件的包围盒 ----------
// 有 盒子.mjs 刷新的现盘包围盒就用它，没有就用第一段的 glb物体.json
const BOXF = fs.existsSync(path.join(OUTD, '件包围盒.json')) ? path.join(OUTD, '件包围盒.json') : path.join(ROOT, '合装/检查/glb物体.json');
console.log('包围盒来自', path.relative(ROOT, BOXF));
const O = JSON.parse(fs.readFileSync(BOXF, 'utf8'));
for (const o of O) {
  const [x0, y0, z0, x1, y1, z1] = o.bb; const nm = o.名 + ' ' + o.网格;
  if (INSIDE.has(o.块)) {
    if (o.块 === 'ATR' && /碰撞/.test(nm)) continue; // 上面已按原网格放进去了（旧的 glb物体.json 里还有它们的包围盒，别再叠一份）
    const coll = /碰撞/.test(nm);
    if (o.片 && !coll) {
      if (SKIP.test(nm)) continue;
      for (const p of o.片) {
        const [a0, b0, c0, a1, b1, c1] = p.bb, lv = levelOf((c0 + c1) / 2), fz = FLOOR[lv];
        if (c1 - fz < 0.3 || c0 > fz + 1.2) continue;
        if (p.真) { for (let i = 0; i < p.真.length; i += 3) zones['col_' + lv].push(p.真[i], p.真[i + 2], -p.真[i + 1]); add('col_' + lv, o.块 + '·真三角', p.真.length / 9); }
        else box('col_' + lv, a0, b0, c0, a1, b1, c1, o.块 + '·片');
      }
      continue;
    }
    if (z1 - z0 > 9) { add('col_F1', '跳过·竖向跨 9 m 以上（ROOF 星星板 A2 那类）'); continue; }
    const lv = levelOf((z0 + z1) / 2), fz = FLOOR[lv];
    if (!coll) {
      if (SKIP.test(nm) || z1 - fz < 0.3 || z0 > fz + 1.2) continue;
      if (Math.max(x1 - x0, y1 - y0) > 8 && Math.min(x1 - x0, y1 - y0) > 1.5) continue;
    }
    box('col_' + lv, x0, y0, z0, x1, y1, z1, o.块);
  } else if (OUTSIDE.has(o.块)) {
    if (WATER.test(nm)) { box('col_out', x0, y0, z1, x1, y1, z1 + 1.0, o.块 + '·水面挡'); continue; }
    if (TREE.test(nm) && z1 - z0 > 3) { const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2; box('col_out', cx - 0.25, cy - 0.25, z0, cx + 0.25, cy + 0.25, z0 + 3, o.块 + '·树干'); continue; }
    if (o.片) { // 离地 1.7 米以上的（棚顶、伞面）不挡人
      if (SKIP.test(nm)) continue;
      for (const p of o.片) {
        const [a0, b0, c0, a1, b1, c1] = p.bb;
        if (c1 < 0.3 || c0 > 1.7) continue;
        if (p.真) { for (let i = 0; i < p.真.length; i += 3) zones.col_out.push(p.真[i], p.真[i + 2], -p.真[i + 1]); add('col_out', o.块 + '·真三角', p.真.length / 9); }
        else box('col_out', a0, b0, c0, a1, b1, c1, o.块 + '·片');
      }
      continue;
    }
    if (SKIP.test(nm) || z1 - z0 < 0.3 || z0 > 1.0) continue;
    if (Math.max(x1 - x0, y1 - y0) > 15 && Math.min(x1 - x0, y1 - y0) > 1.5) continue;
    box('col_out', x0, y0, z0, x1, y1, z1, o.块);
  }
}

// ---------- 补地面 ----------
for (const f of JSON.parse(fs.readFileSync(path.join(ROOT, '合装/工具/补地面.json'), 'utf8'))) box('col_' + f.层, f.x[0], f.y[0], f.顶 - 0.05, f.x[1], f.y[1], f.顶, '补地面·' + f.名);

// ---------- 写 ----------
fs.mkdirSync(path.join(OUTD, '统计'), { recursive: true });
for (const [id, arr] of Object.entries(zones)) {
  const doc = new Document(); const buf = doc.createBuffer();
  doc.getRoot().getAsset().generator = '合装 碰撞.mjs';
  const pos = new Float32Array(arr);
  const prim = doc.createPrimitive().setAttribute('POSITION', doc.createAccessor().setType('VEC3').setArray(pos).setBuffer(buf));
  const node = doc.createNode(id).setMesh(doc.createMesh(id).addPrimitive(prim)).setExtras({ x_collider: true, zone: id });
  doc.createScene(id).addChild(node);
  const out = path.join(OUTD, `${id}.glb`);
  await io.write(out + '.tmp.glb', doc); fs.renameSync(out + '.tmp.glb', out); fs.chmodSync(out, 0o644);
  const b = fs.readFileSync(out);
  const st = { 包: id, 三角: pos.length / 9, 字节: b.length, gzip9字节: zlib.gzipSync(b, { level: 9 }).length, sha8: crypto.createHash('sha256').update(b).digest('hex').slice(0, 8), 来源: cnt[id] };
  fs.writeFileSync(path.join(OUTD, '统计', `${id}.json`), JSON.stringify(st, null, 1));
  console.log(id, '三角', st.三角, '字节', st.字节, 'gzip', st.gzip9字节, JSON.stringify(cnt[id]));
}

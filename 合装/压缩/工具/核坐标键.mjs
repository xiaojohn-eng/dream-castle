// 核游戏要用的东西压完一个不少：x_ 开头的键（值也要一样），和带 x_pane 键的件的贴图坐标。只读。
// 用法：node 核坐标键.mjs <原件夹 blender/out> <块,块> <压完.glb> ...   文件名带 .m. 的和「-手机」原件比；少了就退 1
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
const [src, blocks, ...pkgs] = process.argv.slice(2);
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const near = (a, b) => typeof a === 'number' && typeof b === 'number' ? Math.abs(a - b) < 1e-4 : typeof a === 'object' && a && b ? Object.keys(a).length === Object.keys(b).length && Object.keys(a).every((k) => near(a[k], b[k])) : a === b;
const xk = (n) => Object.fromEntries(Object.entries(n.getExtras() || {}).filter(([k]) => k.startsWith('x_') && k !== 'x_lm'));
// 合包.mjs 有意改的写法，这里照同样的规矩换算原件再比：文字写的数组/对象解成真的；大门开角并成一个带正负的 x_open_deg；几句开门说明并进 x_opens_zh
const norm = (a, node) => {
  const o = Object.fromEntries(Object.entries(a).map(([k, v]) => { if (typeof v === 'string' && /^\s*[[{]/.test(v)) { try { v = JSON.parse(v); } catch { /* 留原样 */ } } return [k, v]; }));
  if (o.x_open_deg_signed !== undefined) { o.x_open_deg = o.x_open_deg_signed; delete o.x_open_deg_signed; }
  const s = [o.x_opens_zh, o.x_opens, o.x_open_dir, o.x_open_note].filter((v) => typeof v === 'string');
  if (s.length) o.x_opens_zh = s.join('；');
  if (o.x_swim_range && !o.x_swim_poly) { o.x_swim_poly = o.x_swim_range; delete o.x_swim_range; } // 鱼的游动范围，网页读新名
  // 新房间用上的三样：动物种类改名 species；鱼的游动盒拆成平面四点和上下两头；门的合页文字换成两个数（孩子房暗门的文字里没数，就拿门自己的原点比）
  const e = node.getExtras() || {};
  if (o.x_species && !e.species) { o.species = o.x_species; delete o.x_species; }
  if (e.anim === 'fish' && typeof o.x_swim_box === 'string') { const b = o.x_swim_box.split(',').map(Number); o.x_swim_poly = [[b[0], b[1]], [b[3], b[1]], [b[3], b[4]], [b[0], b[4]]]; o.x_swim_z = [b[2], b[5]]; delete o.x_swim_box; }
  if (/博古架_暗门$/.test(node.getName()) && e.anim === 'door') { const t = node.getWorldTranslation(); o.x_hinge = [t[0], -t[2]]; }
  else if (['door', 'gate', 'gate_leaf'].includes(e.anim) && typeof o.x_hinge === 'string') { const m = o.x_hinge.match(/-?\d+(\.\d+)?/g); o.x_hinge_note_zh = o.x_hinge; if (m && m.length >= 2) o.x_hinge = [+m[0], +m[1]]; else delete o.x_hinge; }
  delete o.x_opens; delete o.x_open_note; if (typeof o.x_open_dir === 'string') delete o.x_open_dir;
  return o;
};
const pane = (n) => Object.keys(n.getExtras() || {}).some((k) => k.startsWith('x_pane'));
const meshes = (n) => (n.getMesh() ? [n.getMesh()] : n.listChildren().filter((c) => !c.getName() && c.getMesh()).map((c) => c.getMesh()));
// 只看玻璃面：踩格子用的是它；钢边是纯色料，坐标没用
const uvs = (n) => { const s = new Map(); let v = 0; for (const me of meshes(n)) for (const p of me.listPrimitives()) { const a = p.getAttribute('TEXCOORD_0'); if (!a || !/玻璃/.test(p.getMaterial()?.getName() || '')) continue; const e = [0, 0]; for (let i = 0; i < a.getCount(); i++) { a.getElement(i, e); s.set(`${e[0].toFixed(4)},${e[1].toFixed(4)}`, [e[0], e[1]]); v++; } } return [...s.values()]; };
const cover = (a, b) => a.filter((p) => !b.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.02)).length; // a 里有几个在 b 里找不到（差 0.02 以内算同一个）
let bad = 0; const cache = {};
for (const pk of pkgs) {
  const mob = /\.m\.glb$/.test(pk); const ref = new Map();
  for (const b of blocks.split(',')) { const f = path.join(src, `${b}${mob ? '-手机' : ''}.glb`); for (const n of (cache[f] ||= await io.read(f)).getRoot().listNodes()) if (n.getName()) ref.set(n.getName(), n); }
  let keys = 0, panes = 0; const miss = [];
  for (const n of (await io.read(pk)).getRoot().listNodes()) {
    const r = ref.get(n.getName()); if (!n.getName() || !r) continue;
    const a = norm(xk(r), r), b = { ...xk(n), species: n.getExtras()?.species };
    for (const k of Object.keys(a)) { keys++; if (!(k === 'x_hinge' && Array.isArray(a[k]) && Array.isArray(b[k]) ? Math.hypot(a[k][0] - b[k][0], a[k][1] - b[k][1]) < 0.002 : near(a[k], b[k]))) miss.push(`${n.getName()} ${k}`); }
    if (pane(r) && meshes(r).length) { panes++; const u = uvs(r), w = uvs(n); const l = cover(u, w) + cover(w, u); if (l) miss.push(`${n.getName()} 坐标 ${u.length} 种→${w.length} 种，对不上 ${l}`); }
  }
  bad += miss.length;
  console.log(`${path.basename(pk)} x_ 键 ${keys} 个、带格子坐标的件 ${panes} 个，少了 ${miss.length} ${miss.slice(0, 6).join('；')}`);
}
process.exit(bad ? 1 : 0);

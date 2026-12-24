// 按 合装/scene.json 把它指的网页文件逐个读回。
// 包：web/public/data/<files> 用 three 0.188 GLTFLoader 实载，meshopt 真解码；KTX2 在 node 里不能上显卡，换空 Texture，但核外部贴图文件在。
//     另核文件 sha256 前 8 位 = sha8、字节 = bytes；有光照图的包核网格里有 x_lm 节点、带 TEXCOORD_1。
// 共用贴图、光照图、过山车数据：核文件在、字节对。
// 一个进程读完，每个文件后回收；峰值内存超 1.4 GB 就停（退出码 3）。有一处不对退出码 1。
// 用法：nice -n 10 node --expose-gc 读回场景.mjs <scene.json> [结果.json]
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
if (typeof globalThis.ProgressEvent === 'undefined') {
  globalThis.ProgressEvent = class ProgressEvent extends Event { constructor(t, i = {}) { super(t); this.lengthComputable = !!i.lengthComputable; this.loaded = i.loaded || 0; this.total = i.total || 0; } };
}
if (typeof globalThis.self === 'undefined') globalThis.self = globalThis; // GLTFLoader 取 self.URL
const THREE = await import('three');
const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js');
const { MeshoptDecoder } = await import('three/examples/jsm/libs/meshopt_decoder.module.js');

const ROOT = (process.env.CASTLE_ROOT || decodeURIComponent(new URL('../..', import.meta.url).pathname).replace(/\/$/, '')) + '/';
const PUB = ROOT + 'web/public/data/';
const [scenePath, outJson] = process.argv.slice(2);
const scene = JSON.parse(fs.readFileSync(scenePath, 'utf8'));
const sha8 = (b) => crypto.createHash('sha256').update(b).digest('hex').slice(0, 8);
const pub = (rel) => PUB + (rel.startsWith('data/') ? rel.slice(5) : rel);
const msgs = [];
const ow = console.warn, oe = console.error;
console.warn = (...a) => msgs.push('警告：' + a.join(' ').slice(0, 300));
console.error = (...a) => msgs.push('错误：' + a.join(' ').slice(0, 300));
const peak = () => process.resourceUsage().maxRSS / 1048576; // GiB

async function load(p, buf) {
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  const loader = new GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);
  const missingTex = [];
  const dir = path.dirname(p);
  loader.setKTX2Loader({
    load(url, onLoad) {
      if (!String(url).startsWith('blob:') && !fs.existsSync(decodeURIComponent(String(url)))) missingTex.push(`外部贴图缺：${url}`);
      const t = new THREE.Texture(); setTimeout(() => onLoad(t), 0); return t;
    },
  });
  loader.register((parser) => ({
    name: 'stub_textures',
    loadTexture: (ti) => {
      const tdef = parser.json.textures[ti];
      const src = tdef.extensions?.KHR_texture_basisu?.source ?? tdef.source;
      const im = parser.json.images[src];
      if (!im) missingTex.push(`贴图 ${ti} 没有图源`);
      else if (im.uri && !fs.existsSync(path.resolve(dir, decodeURIComponent(im.uri)))) missingTex.push(`外部贴图缺：${im.uri}`);
      return Promise.resolve(new THREE.Texture());
    },
  }));
  const gltf = await new Promise((res, rej) => loader.parse(ab, dir + '/', res, rej));
  return { gltf, missingTex };
}

const rows = [];
const originBad = []; // 会动的件：原点离自己的包围盒太远
const moving = movingNodes(scene.anim || {});
const spinSeen = {}; // 会转的节点：名字 → { 档: {包, 实例化, 写了什么} }
let bad = 0;
const seen = new Set();
for (const p of scene.packages) {
  for (const [tier, rel] of Object.entries(p.files || {})) {
    const r = { 包: p.id, 档: tier, 文件: rel, 过: false };
    rows.push(r);
    const fp = pub(rel);
    if (!fs.existsSync(fp)) { r.错 = '文件不在'; bad++; continue; }
    const buf = fs.readFileSync(fp);
    r.字节 = buf.length; r.sha8 = sha8(buf);
    const wantSha = (p.sha8 || {})[tier], wantBytes = (p.bytes || {})[tier];
    const shaOk = r.sha8 === wantSha && rel.includes(r.sha8), bytesOk = r.字节 === wantBytes;
    if (!shaOk) r.sha不对 = `scene 写 ${wantSha}`;
    if (!bytesOk) r.字节不对 = `scene 写 ${wantBytes}`;
    const n = buf.readUInt32LE(12); const j = JSON.parse(buf.subarray(20, 20 + n).toString('utf8'));
    // 那次贴图丢了：显示包里的 role=collider 碰撞代理件只报数（等重烘、重压时是已知的），不判不过
    if (p.kind !== 'col') {
      const nc = (j.nodes || []).filter((x) => x.extras && x.extras.role === 'collider').length;
      if (nc) r.碰撞件 = nc;
    }
    if ((p.lightmaps || []).length) {
      r.x_lm节点 = (j.nodes || []).filter((x) => x.extras && 'x_lm' in x.extras).length;
      r.带UV1图元 = (j.meshes || []).flatMap((m) => m.primitives).filter((pr) => 'TEXCOORD_1' in pr.attributes).length;
      // 网格的 x_lm 取值要都是这包挂的光照图的 index（约定 v2：lightmaps[].index 和网格 extras 的 x_lm 对应）
      const allow = new Set((scene.lightmaps || []).filter((l) => p.lightmaps.includes(l.id)).map((l) => l.index));
      const vals = [...new Set((j.nodes || []).filter((x) => x.extras && 'x_lm' in x.extras).map((x) => x.extras.x_lm))];
      r.x_lm取值 = vals;
      const out = vals.filter((v) => !allow.has(v));
      if (out.length) r.x_lm对不上 = `网格里 x_lm=${out.join(',')}，挂的光照图 index 只有 ${[...allow].join(',')}`;
    }
    for (const x of j.nodes || []) if (x.extras?.anim === 'spin') ((spinSeen[x.name] ||= {})[tier] ||= []).push({ 包: p.id, 实例化: !!x.extensions?.EXT_mesh_gpu_instancing });
    const key = fp;
    if (seen.has(key)) { r.过 = shaOk && bytesOk; r.注 = '同一文件前面已实载'; if (!r.过) bad++; continue; }
    seen.add(key);
    const m0 = msgs.length;
    try {
      const { gltf, missingTex } = await load(fp, buf);
      let meshes = 0, inst = 0, skinned = 0, lights = 0, unbound = 0;
      gltf.scene.traverse((o) => { if (o.isInstancedMesh) inst++; else if (o.isSkinnedMesh) skinned++; else if (o.isMesh) meshes++; if (o.isLight) lights++; });
      for (const clip of gltf.animations) for (const t of clip.tracks) {
        const pb = THREE.PropertyBinding.parseTrackName(t.name);
        if (!THREE.PropertyBinding.findNode(gltf.scene, pb.nodeName)) unbound++;
      }
      Object.assign(r, { 网格: meshes, 实例网格: inst, 骨骼网格: skinned, 灯: lights, 动画: gltf.animations.length, 绑不上轨道: unbound, 缺图: missingTex.length, 报错: msgs.length - m0 });
      if (missingTex.length) r.缺图样 = missingTex.slice(0, 3);
      if (msgs.length > m0) r.报错样 = msgs.slice(m0, m0 + 3);
      const lmOk = (p.lightmaps || []).length ? (r.x_lm节点 > 0 && r.带UV1图元 > 0 && !r.x_lm对不上) : true;
      if (!lmOk) r.光照图对不上 = '挂了光照图，网格里没有 x_lm 或 TEXCOORD_1';
      r.过 = shaOk && bytesOk && !missingTex.length && msgs.length === m0 && !unbound && lmOk;
      if (!['first', 'col'].includes(p.kind)) checkOrigins(p.id, tier, gltf.scene);
      gltf.scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); });
    } catch (e) {
      r.错 = '载入失败：' + String(e && e.message || e).slice(0, 300);
    }
    if (!r.过) bad++;
    if (globalThis.gc) globalThis.gc();
    if (peak() > 1.4) { console.warn = ow; console.error = oe; console.log(`峰值内存 ${peak().toFixed(2)} GiB 超 1.4，停在 ${p.id}.${tier}`); process.exit(3); }
  }
}

// 共用贴图、光照图、过山车数据：在不在、字节对不对
const side = [];
for (const t of scene.textures_shared || []) {
  for (const [tier, rel] of Object.entries(t.files || {})) {
    const fp = pub(rel); const ok = fs.existsSync(fp) && fs.statSync(fp).size === (t.bytes || {})[tier];
    if (!ok) { bad++; side.push({ 贴图: t.id, 档: tier, 文件: rel, 错: fs.existsSync(fp) ? '字节不对' : '文件不在' }); }
  }
}
for (const l of scene.lightmaps || []) {
  for (const [tier, rel] of Object.entries(l.files || {})) {
    const fp = pub(rel);
    if (!fs.existsSync(fp)) { bad++; side.push({ 光照图: l.id, 档: tier, 文件: rel, 错: '文件不在' }); }
  }
}
for (const [tier, rel] of Object.entries(scene.ground?.files || {})) {
  const fp = pub(rel); const want = (scene.ground.bytes || {})[tier];
  if (!fs.existsSync(fp)) { bad++; side.push({ 地面图: tier, 文件: rel, 错: '文件不在' }); }
  else if (want !== undefined && fs.statSync(fp).size !== want) { bad++; side.push({ 地面图: tier, 文件: rel, 错: '字节不对' }); }
}
const cf = scene.anim?.coaster?.file;
if (cf && !fs.existsSync(ROOT + '合装/导出/anim/' + path.basename(cf))) { bad++; side.push({ 过山车: cf, 错: '合装/导出/anim 里没有' }); }

// 会动的件：网页绕着原点转、照着原点摆。原点（anim.origins 里有就用它，没有就用模型里的）离自己的包围盒超过 1 米就报红。
// 压缩会挪模型里的原点，漏进原点表的在这里拦住。铰链门只看水平方向（合页轴竖直，原点写在地面不要紧）；另写了 x_hinge 的门、推拉门不靠原点，不查。
function movingNodes(a) {
  const m = new Map(), put = (n, 类, flat = false) => { if (n) m.set(n, { 类, flat }); };
  for (const d of a.doors || []) if (!Array.isArray(d.x_hinge) && d.x_move !== 'slide') put(d.node, '门', true);
  for (const n of a.coaster?.cars || []) put(n, '过山车');
  for (const x of a.clock_hands || []) put(x.node, '钟针');
  for (const x of a.pendulums || []) if (!Array.isArray(x.x_pivot)) put(x.node, '钟摆'); // 写了吊点的不靠原点
  for (const x of a.animals || []) put(x.node, '动物');
  for (const f of a.fish || []) for (const n of f.nodes || [f.node]) put(n, '鱼');
  for (const f of a.fountains || []) put(f.node, '喷泉', true);
  put(a.elevator?.cab?.node, '轿厢');
  return m;
}
function checkOrigins(pkg, tier, g) {
  g.updateMatrixWorld(true);
  for (const [name, w] of moving) {
    const o = g.getObjectByName(name) || g.getObjectByName(THREE.PropertyBinding.sanitizeNodeName(name));
    if (!o) continue;
    w.见过 = true;
    const t = scene.anim.origins?.[name], at = t ? new THREE.Vector3(t[0], t[2], -t[1]) : o.getWorldPosition(new THREE.Vector3());
    const box = new THREE.Box3().setFromObject(o);
    if (box.isEmpty()) { originBad.push({ 会动的: name, 类: w.类, 包: pkg, 档: tier, 错: '里头没有网格' }); continue; }
    if (w.flat) at.y = Math.min(Math.max(at.y, box.min.y), box.max.y);
    const d = box.distanceToPoint(at);
    if (w.类 === '门') { // 合页该在门板的边上；落在中间一半里，门会绕着自己打转
      const s = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3()), L = Math.hypot(s.x, s.z);
      if (Math.hypot(at.x - c.x, at.z - c.z) < L / 4) originBad.push({ 会动的: name, 类: w.类, 包: pkg, 档: tier, 错: '合页在门板中间，要补 x_hinge' });
    }
    if (d > 1) originBad.push({ 会动的: name, 类: w.类, 包: pkg, 档: tier, 错: `原点离它自己 ${d.toFixed(1)} 米${t ? '（原点表写错了）' : '（压缩挪了原点，原点表里没有它）'}` });
  }
}
for (const [n, w] of moving) if (!w.见过) originBad.push({ 会动的: n, 类: w.类, 错: '哪个包里都没有' });
for (const s of originBad) { bad++; side.push(s); }

// 会转的设施（约定 v3）：中心、轴、转速齐全；同组转速一样；两档节点都在、没做成实例；座舱原点在吊轴上；glb 里标了 spin 的都进了 scene
const spinErr = checkSpins(scene.anim?.spins || [], spinSeen);
for (const s of spinErr) { bad++; side.push(s); }
function checkSpins(spins, found) {
  const out = [], byGroup = {}, names = new Set();
  const num = (v) => typeof v === 'number' && Number.isFinite(v), v3 = (a) => Array.isArray(a) && a.length === 3 && a.every(num);
  for (const s of spins) {
    const e = (错) => out.push({ 会转的: s.node, 错 });
    if (names.has(s.node)) e('节点名重复'); names.add(s.node);
    const okC = v3(s.x_spin_center), okA = ['x', 'y', 'z'].includes(s.x_spin_axis), okR = num(s.x_rpm);
    if (!okC) e('中心不齐（要三个数）');
    if (!okA) e('轴不对（要 x、y、z）');
    if (!okR) e('转速不齐（要一个数）');
    if (!s.x_spin_group) e('没写 x_spin_group');
    else (byGroup[s.x_spin_group] ||= []).push(s);
    if (s.x_upright !== undefined && typeof s.x_upright !== 'boolean') e('x_upright 要写 true 或 false');
    if (s.x_bob_m !== undefined && !(num(s.x_bob_m) && num(s.x_bob_period_s) && s.x_bob_period_s > 0 && num(s.x_phase_deg ?? 0))) e('上下起伏的行程、周期、相位不齐');
    if (okC && okA && v3(s.pos) && s.x_upright === true) { // 只看离转轴多远
      const k = 'xyz'.indexOf(s.x_spin_axis), r = Math.hypot(...s.pos.map((v, i) => (i === k ? 0 : v - s.x_spin_center[i])));
      if (r < 0.2 || r > 15) e(`座舱原点离转轴 ${r.toFixed(1)} 米，没放在吊轴上`);
    }
    for (const t of ['d', 'm']) {
      const f = found[s.node]?.[t];
      if (!f) e(`${t} 档模型里没有这个节点`);
      else if (f.some((x) => x.实例化)) e(`${t} 档做成了实例，单件转不了`);
    }
  }
  for (const [g, a] of Object.entries(byGroup)) if (new Set(a.map((s) => s.x_rpm)).size > 1) out.push({ 会转的组: g, 错: '同组转速不一样：' + [...new Set(a.map((s) => s.x_rpm))].join('、') });
  for (const n of Object.keys(found)) if (!names.has(n)) out.push({ 会转的: n, 错: '模型里标了 spin，scene.json 里没有' });
  return out;
}

console.warn = ow; console.error = oe;
const sum = {
  scene: path.basename(scenePath), scene_sha8: sha8(fs.readFileSync(scenePath)),
  包文件: rows.length, 实载: seen.size, 不过: rows.filter((r) => !r.过).length,
  共用贴图: (scene.textures_shared || []).length, 光照图: (scene.lightmaps || []).length, 地面图: Object.keys(scene.ground?.files || {}).length, 旁项不对: side.length, 会动的件: moving.size, 原点不对: originBad.length,
  会转的: (scene.anim?.spins || []).length, 会转的组: new Set((scene.anim?.spins || []).map((s) => s.x_spin_group || s.node)).size,
  显示包带碰撞件: rows.filter((r) => r.碰撞件).map((r) => `${r.包}.${r.档}:${r.碰撞件}`),
  峰值内存GiB: +peak().toFixed(2),
};
if (outJson) fs.writeFileSync(outJson, JSON.stringify({ 汇总: sum, 包: rows, 旁项: side }, null, 1));
for (const r of rows.filter((x) => !x.过)) console.log('不过', JSON.stringify(r));
for (const s of side) console.log('旁项', JSON.stringify(s));
console.log(JSON.stringify(sum));
process.exit(bad ? 1 : 0);

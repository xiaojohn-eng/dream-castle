// 看得见的世界：天空、光、按包加载模型、合起来画、只画看得见的房间。
// 分包下载用看房那边的 viewer/packages.js，会动的东西用 viewer/anim2.js，只用不改。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { PackageSet, blockOf } from '../viewer/packages.js';
import { Anim2 } from '../viewer/anim2.js';
import { 合并慢, 定住 } from './合并.js';
import { 先编, 解包, 活计, 冷藏, 图们, 放内存 } from './慢慢搬.js';
import TOYS from './数据/toys.json';
import { seeThrough, chain, WHO, FOOT, KEY } from './透.js';
import { 连形, 连画, 分两面, 一料一法, 记到, 排号 } from './连着画.js'; import { 分盒 } from './当下判.js';
import { 穿玻璃 } from './玻璃.js';
import { 随灯 } from './屋里亮.js';
const 少画 = true; // 「哪里看得见哪里」：「表过了」，打开。要关就改成 false

export const TIERS = {
  // look：游戏档的开关。true = 挂上画质那边做的外景（天空、草地、远山、树、水，viewer/for-game.js），false = 最省的画法；网址加 &look=0 / &look=1 可以临时换
  low: { pkg: 'm', pr: 1.5, light: 'lite', shadow: 0, far: 420, room: 11, aa: false, look: true },
  mid: { pkg: 'd', pr: 1.25, light: 'lite', shadow: 1024, far: 600, room: 15, aa: true, look: true },
  high: { pkg: 'd', pr: 2, light: 'full', shadow: 2048, far: 900, room: 20, aa: true, look: true },
};
const INT = new Set(['shell', 'furn']);
const levelAt = (y) => (y < 4.3 ? 'F1' : y < 9.6 ? 'F2' : 'RF');
function dPoly(x, y, poly) { let c = false, d = 1e9; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [a, b] = poly[i], [e, f] = poly[j]; if (b > y !== f > y && x < ((e - a) * (y - b)) / (f - b) + a) c = !c; const dx = a - e, dy = b - f, L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - e) * dx + (y - f) * dy) / L)) : 0; d = Math.min(d, Math.hypot(x - e - t * dx, y - f - t * dy)); } return c ? 0 : d; }

/** 要单独留着的件名。手机档把一样东西拆成几份的，叫 名、名~2、名~3，三份都算 */
class Names extends Set { has(n) { return super.has(n) || (!!n && n.includes('~') && super.has(n.replace(/~\d+(_\d+)?$/, ''))); } }
const 钩过 = new WeakMap(); // 哪一包叫过哪些钩子
const 先墙 = ['shell_F1_FOYER', 'shell_F1_HALL', 'shell_F2_GALLERY']; // 进门头一眼看见的三间墙
const 挡墙 = new Set(['F1_FOYER', 'F1_FOYER_W', 'F1_LIVING', 'F1_DINING', 'F1_KITCHEN', 'F1_SERVERY', 'F1_SUN', 'F1_PLAY', 'F2_GALLERY', 'F2_GATE', 'F2_CORR_E']); // 这几间的墙前头挡着自家家具包里的护墙板，挡住的那片烤出来就是黑的（65 间两档都扫过，别的屋没有）
const 摞图 = new WeakMap(); // 哪种料用着哪一摞图：图藏在着色器里，放显存时要靠这张单子认
let noAA = false; // 画布没开抗锯齿（手机省电档）
/** 给材质穿上着色（顶点颜色还原、屋里提亮、挡住就半透）。贴光照图时 packages.js 会复制材质，复制品也要穿 */
function dress(q, col, 摞) {
  const inside = q.isMeshBasicMaterial;
  const 淡 = inside && !/^合料_图/.test(q.name); if (col) chain(q, 淡 ? '色内' : '色', (s) => { s.vertexShader = s.vertexShader.replace('#include <color_vertex>', `#include <color_vertex>\n#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )\n ${淡 ? 'vColor.rgb *= mix(vColor.rgb, vec3(1.0), 0.32);' : 'vColor.rgb *= vColor.rgb;'}\n#endif`); }); // 顶点颜色开过根号存 8 位，这里乘回来；屋里没有反光，深色件提亮一点
  if (摞) 摞图.set(q, 摞); if (摞) chain(q, '摞', (s) => { s.uniforms.tStack = { value: 摞 }; s.vertexShader = 'attribute vec3 uvl; varying vec3 vStack;\n' + s.vertexShader.replace('#include <uv_vertex>', '#include <uv_vertex>\n vStack = uvl;'); s.fragmentShader = 'uniform sampler2DArray tStack; varying vec3 vStack;\n' + s.fragmentShader.replace('#include <map_fragment>', 'diffuseColor *= texture(tStack, vStack);'); }); // 一包里同样大小的图叠成一摞，第三个数是第几张
  if (inside) chain(q, '亮', (s) => { s.fragmentShader = s.fragmentShader.replace('reflectedLight.indirectDiffuse += lightMapTexel.rgb * lightMapIntensity * RECIPROCAL_PI;', '{ vec3 lq = lightMapTexel.rgb * lightMapIntensity * vec3(1.80, 2.24, 3.05); reflectedLight.indirectDiffuse += (mix(vec3(dot(lq, vec3(0.3, 0.6, 0.1))), lq, 0.4) + vec3(0.235, 0.25, 0.28)) * RECIPROCAL_PI; }'); }); // 屋里白天的亮度，数和三维看房一样（look.js 的 ONE、FILL）
  if (noAA) Object.defineProperty(q, 'alphaToCoverage', { get: () => false, set() {}, configurable: true }); // 叶子的软边要靠抗锯齿才成立。没开时边上的像素会变半透明，透出网页的浅底色，成了一圈白点；所以不让外景那边打开它
  if (inside) { 穿玻璃(q); 随灯(q); } seeThrough(q); q.clone = function () { const c = new this.constructor().copy(this); delete c.userData.透; return dress(c, col, 摞); }; return q;
}
export class World {
  constructor(canvas, tier, look) {
    this.canvas = canvas; this.tierName = tier; this.T = { ...TIERS[tier] }; if (look !== undefined) this.T.look = look; this.disposed = false; this.time = 'day'; this.mode = 'walk'; this.clipMats = { add() {}, has: () => false }; /* 剖面只有看房页用。以前这张单子把合并以前的老料、老图全抓着，一直放不掉 */ this.hooks = [];
    const r = (this.renderer = new THREE.WebGLRenderer({ canvas, antialias: this.T.aa, powerPreference: 'high-performance', stencil: false })); noAA = !r.getContext().getContextAttributes().antialias;
    r.debug.checkShaderErrors = !!import.meta.env?.DEV || /[?&]shader=1/.test(location.search); /* 查着色器写没写错要停下来等显卡，正式版不查；自测时网址加 &shader=1 */ r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.0; r.info.autoReset = false; r.setPixelRatio(Math.min(devicePixelRatio, this.T.pr));
    const s = (this.scene = new THREE.Scene()); this.camera = new THREE.PerspectiveCamera(58, 1, 0.12, 2600);
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(1500, 24, 12), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, vertexShader: 'varying vec3 p; void main(){ p = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); gl_Position.z = gl_Position.w; }', fragmentShader: 'varying vec3 p; void main(){ vec3 d = normalize(p); float y = max(d.y, 0.0); vec3 c = mix(vec3(.72,.85,.94), vec3(.10,.33,.68), pow(y, .55)); float s = max(dot(d, normalize(vec3(-60.,90.,50.))), 0.0); c += vec3(1.,.95,.85) * (pow(s, 900.) * 3. + pow(s, 14.) * .16); gl_FragColor = vec4(c, 1.); }' })); this.sky.frustumCulled = false; this.sky.renderOrder = -1; s.add(this.sky);
    this.hemi = new THREE.HemisphereLight(0xdfefff, 0x7a8a5c, 2.1); s.add(this.hemi); this.sun = new THREE.DirectionalLight(0xfff0d8, 3.0); this.sun.position.set(-60, 90, 50); s.add(this.sun, this.sun.target);
    s.fog = new THREE.Fog(0xcfe2ef, 120, this.T.far);
    if (this.T.shadow) { r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; this.sun.castShadow = true; const c = this.sun.shadow; c.mapSize.set(this.T.shadow, this.T.shadow); Object.assign(c.camera, { left: -26, right: 26, top: 26, bottom: -26, near: 1, far: 220 }); c.bias = -0.0006; c.normalBias = 0.05; }
    this.root = new THREE.Group(); s.add(this.root); for (const o of [s, this.root]) { o.updateMatrix(); o.matrixAutoUpdate = false; } /* 这两个从来不动；它们一算，下面就全得跟着算 */ this.matCache = new Map(); this.merged = {}; this.rooms = [];
    this.连 = new 连画(r, s); this.活 = new 活计(); this.动时 = 0; this.冷 = new 冷藏(this, 摞图); this.断 = false; canvas.addEventListener('webglcontextlost', () => { this.断 = true; this.断表 = setTimeout(() => this.请刷新(), 10000); }); canvas.addEventListener('webglcontextrestored', () => { clearTimeout(this.断表); if (this.disposed) return; let t = 0; try { t = +sessionStorage.getItem('castle-断') || 0; sessionStorage.setItem('castle-断', Date.now()); } catch {} if (Date.now() - t < 60000) this.请刷新(); else location.reload(); }); /* 一分钟里只自己重开一回；十秒还没接上，就请人点一下 */ // 显卡断了：先停画；接上了就重开这一页（网页里那份早放掉了，补不回来）
  }
  async init(progress) {
    const scene = (this.sceneDef = await (await fetch('data/scene.json')).json());
    this.ktx2 = new KTX2Loader().setTranscoderPath('libs/basis/').detectSupport(this.renderer); const draco = new DRACOLoader().setDecoderPath('libs/draco/gltf/');
    this.gltf = new GLTFLoader().setKTX2Loader(this.ktx2).setDRACOLoader(draco).setMeshoptDecoder(解包(MeshoptDecoder, this.T.pkg === 'm' ? 1 : 2)); // 解包放后台线程
    this.pk = new PackageSet(this, scene, this.T.pkg); this.pk.checkMaps = () => {}; // 贴图抽查是看房那边的事
    { const pk = this.pk, 贴 = pk.applyLightmaps.bind(pk), 下 = pk.load.bind(pk); this.贴光 = 贴; this.下 = 下; pk.applyLightmaps = (p, g) => { if (p.id === 'first') 贴(p, g); }; /* 别的包等拼好了再贴 */ pk.load = (id, on) => (this.冷.有(id) || this.冷.册.get(id)?.化 ? this.冷.化(id) : 下(id, on)); /* 走远收进盘里的，叫它下就是去取 */ }
    // 会动的节点名：这些不合。外面那些没写动画的门，按互动表补进去
    const a = (scene.anim ||= {}); a.doors ||= []; for (const [node, x, z, deg] of TOYS.doors || []) if (!a.doors.some((d) => d.node === node)) a.doors.push({ node, x_hinge: [x, -z], x_open_deg: deg });
    const K = (this.keepNames = new Names()), put = (n) => { if (n) { K.add(n); K.add(THREE.PropertyBinding.sanitizeNodeName(n)); } };
    for (const k of ['doors', 'waters', 'fountains', 'animals', 'clock_hands', 'pendulums', 'spins']) for (const d of a[k] || []) { put(d.node); (d.x_with || []).forEach(put); }
    for (const c of TOYS.cars || []) put(c[8]); for (const w of TOYS.swings || []) [...w.nodes, ...w.ropes].forEach(put); for (const f of a.fish || []) (f.nodes || [f.node]).forEach(put); (a.coaster?.cars || []).forEach(put); put(a.elevator?.cab?.node); for (const d of a.elevator?.doors || []) put(d.node); ['ELEV_DOOR_L', 'ELEV_DOOR_R'].forEach(put);
    this.rooms = (scene.rooms || []).filter((q) => q.polygon).map((q) => ({ id: q.id, level: q.level, poly: q.polygon, name: q.name_zh, near: 99 }));
    this.anims = new Anim2(this, { ...a, animals: a.animals }); { const A = this.anims, 找 = A.find.bind(A); A.find = (n) => { const M = this.名册; if (!M) return 找(n); let o = n && M.get(n); if (!o) return null; while (o.parent?.name === n) o = o.parent; return o; }; } // 一包到了要认几百个名字，以前每个名字都把全城堡翻一遍
    await this.pk.load('first', (l, t) => progress?.(t ? l / t : 0)).catch(() => {});
    this.anims.bind();
  }
  // ---------- 给 packages.js、anim2.js 用的口子 ----------
  /** 一包下来了。首屏那包当场拼；别的排队，分许多帧拼好、备好、传好，才算「到了」。没好之前名单上写着「正在下」，旧样子先留着 */
  onPackageLoaded(id, p, g) {
    g.userData.到 = 记到(); // 第几包到的：料的先后照它排
    if (id === 'first') { const it = this.装(id, p, g); while (!it.next().done); return; }
    const pk = this.pk; delete pk.groups[id]; g.removeFromParent(); (this.装着 ||= new Set()).add(id); try { if (!INT.has(p.kind)) { (this.院框 ||= new Map()).set(id, new THREE.Box3().setFromObject(g)); this.排院(); } this.先要光(p); } catch (e) { console.warn('这包没算出先后，排最后，照样装', id, e); }
    pk.pending[id] = this.活.加(id, this.装(id, p, g), () => this.急(p)).catch((e) => { console.warn('这包没装好', id, e); if (!g.parent) this.root.add(g); g.visible = !INT.has(p.kind); }).then(() => { pk.groups[id] = g; delete pk.pending[id]; this.装着.delete(id); this.补钩(id, g); if (this.disposed) return g; if (pk.near.length) pk.swapNear(); this.重看(); if (放内存 && !g.userData.不存) this.存(id); return g; });
  }
  /** 往盘里存一包：等人站住了再写，写盘那几下就碰不上走路。一直在跑的，最多等 45 秒 */
  存(id) { const S = (this.要存 ||= new Set()); if (S.has(id)) return; S.add(id); const me = this; this.活.加(`存${id}`, (function* () { const t = performance.now(); if (!me.冷.册.get(id)?.不存) while (performance.now() - me.动时 < 500 && performance.now() - t < 45000) yield new Promise((r) => setTimeout(r, 250)); yield* me.冷.存(id); })(), 8).catch((e) => console.warn('没存成，照旧留着', id, e)).then(() => S.delete(id)); }
  /** 院子、外墙谁先：离人近、在画面里露得多的先，画面外的最后。半秒排一回 */
  排院() {
    const c = this.camera, p = this.站 || c.position, F = new THREE.Frustum().setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse)), v = new THREE.Vector3(); this.院先 = new Map();
    for (const [id, b] of this.院框 || []) { let 露 = 0; for (let i = 0; i < 98; i++) if (F.containsPoint(v.set((i % 7) / 6, i % 14 < 7 ? 0 : 1, Math.floor(i / 14) / 6).multiply(b.max.clone().sub(b.min)).add(b.min))) 露++; const d = b.distanceToPoint(v.set(p.x, p.y, p.z)); const n = (露 ? d / (露 / 98) : 5e3 + d) / 3e5; this.院先.set(id, n < 0.02 ? n : 0.02); }
  }
  /** 前头还有没露面的院子、外墙：这包先只拼，不碰显卡 */
  让着(id) { const L = [...this.装着].filter((k) => !INT.has(this.pk.byId[k]?.kind) && !this.等光?.has(k)), 级 = (k) => this.急(this.pk.byId[k]), i = L.indexOf(id), a = 级(id); return L.some((k, j) => { const b = 级(k); return b < a || (b === a && j < i); }); }
  /** 人站的那间、门口的那间最急，院子其次 */
  急(p) { if (!p.room) return 2 + (this.院先?.get(p.id) ?? 0.02); if (p.room === this.inside?.id || p.room === this.要去) return 0; const r = this.站 && this.rooms.find((q) => q.id === p.room); if (!r) return 3; const d = dPoly(this.站.x, -this.站.z, r.poly); if (this.楼里 && d < 7 && /HALL|GALLERY|PAVILION/.test(r.id)) return 0.4 + d / 100; /* 大厅上下通着，抬头就看见：排在墙后的屋子前头 */ return r.level === levelAt(this.站.y) && d < 6 ? 0.5 + d / 100 : 1 + Math.min(1.9, d / 40); }
  /** 这个地方在哪间，没有就回最近的一间（6 米里） */
  哪间(p) { const l = levelAt(p.y + 0.3); let a = null, d = 6; for (const r of this.rooms) if (r.level === l) { const e = dPoly(p.x, -p.z, r.poly); if (e < d) { d = e; a = r.id; } } return a; }
  /** 刚有一包好了：马上看一遍谁该露面，不等下一个半秒 */
  重看() { if (this.站) this.stream(this.站, this.camera.position); }
  *装(id, p, g) {
    const 求 = new Map(), 首 = id === 'first', t = performance.now(), inside = INT.has(p.kind); if (首 && (p.kind === 'facade' || p.kind === 'out')) this.pk.hideFirstFor(p);
    g.traverse((o) => { if (o.isMesh) for (const m of [].concat(o.material)) if (m.transmission > 0) { m.transmission = 0; m.transparent = true; m.opacity = Math.min(m.opacity, 0.28); m.depthWrite = false; } });
    // 玩偶外面那层毛片（料名带「毛壳」）比身子亮，在游戏的平光里成了一块块花斑，连笑脸都盖住：不画它，身子自己有毛纹，还少画四十多次
    g.traverse((o) => { if (o.isMesh && /毛壳/.test(o.material.name)) o.visible = false; }); yield;
    const cell = inside ? 0 : p.id === 'out_far' ? 0 : p.id === 'facade' ? 12 : 36;
    this.merged[id] = yield* 合并慢(g, {
      keep: (o) => this.keepNames.has(o.name) || o.isSkinnedMesh || o.isBone || !!g.userData.tracks?.has(o.name), alive: (o) => !!g.userData.tracks?.has(o.name),
      lite: this.T.light === 'lite' || inside, 叠: id === 'first' ? null : inside ? '里' : '外', 手机: this.T.pkg === 'm', 金: inside, group: id === 'first' ? (o) => { let b = null; for (let q = o; q && q !== g && !b; q = q.parent) b = blockOf(q.name || ''); return b ? `${b}${b === 'FTN' ? '_' : ''}` : ''; } : null,
      chunk: cell ? (x, z) => `${Math.floor(x / cell)},${Math.floor(z / cell)}${id === 'first' ? (z > 0 ? 'S' : 'N') : ''}` : null,
      material: (b) => { const m = this.material(b, inside); if (!求.has(m)) 求.set(m, 记到()[0]); return m; }, 可放: true,
    });
    yield* this.tidy(id, g); this.merged[id].ms = Math.round(performance.now() - t); yield;
    g.traverse((o) => { if (o.isMesh) { o.castShadow = !!this.T.shadow && !inside && !this.T.look && !o.material.transparent && !o.userData.ground; o.receiveShadow = !!this.T.shadow; } });
    if (this.T.shadow && this.T.look && !inside) for (const m of this.movers || []) if (m.pkg === g) m.o.traverse((o) => { if (o.isMesh && !o.material.transparent) o.castShadow = true; }); // 不动的东西，影子在外景那张整图里；这里只投会动的
    if (inside) { g.visible = false; g.userData.room = p.room; } if (!首) { g.visible = false; this.root.add(g); } /* 摘下来的时候一直露着：合并只认露着的件 */
    this.名册 = new Map(); this.root.traverse((o) => { if (o.name && !this.名册.has(o.name)) this.名册.set(o.name, o); }); try { this.anims?.bind(); } finally { this.名册 = null; } yield;
    const 过 = new Set(); 钩过.set(g, 过); for (const h of this.hooks) { 过.add(h); h(id, p, g); if (!首) yield; } 定住(g, this.keepNames); if (首) { 排号(g, g.userData.到, 求); return; }
    let 晚 = null; if (p.lightmaps?.length) { (this.等光 ||= new Set()).add(id); const 齐 = yield Promise.race([this.光齐(p).then(() => true), new Promise((r) => setTimeout(r, 700))]); this.等光.delete(id); if (齐 && !this.板欠(p, g)) { this.贴光(p, g); yield Promise.resolve(); this.亮到位(); } else { 晚 = []; g.traverse((o) => { if (o.isMesh && o.geometry?.attributes?.uv1) 晚.push([o, o.material]); }); } } // 0.7 秒里日光、灯光两层都到了：贴好再露面。没到齐：先不贴，照平亮的样子露面，两层都到了再一次贴上。只贴日光那层，照不到太阳的墙是黑的
    this.补钩(id, g); 排号(g, g.userData.到, 求); 一料一法(g); this.分 = (this.分 || 0) + 分两面(g); yield* 分盒(g); // 每件分几只小盒子：墙后看不见的当帧就不画（当下判.js）
    if (!inside) this.并 = (this.并 || 0) + (yield* 连形(g)); // 同一种料的几块放进一份形里，画的时候一次交
    if (!inside) for (const 到 = performance.now() + 10000; this.让着(id) && performance.now() < 到; ) yield new Promise((r) => setTimeout(r, 30)); // 最多让 10 秒
    this.补钩(id, g); yield* this.冷.热(g, inside && this.急(p) >= 1 ? 3 : inside || this.T.pkg === 'm' ? 5 : 8, { 外: !inside }); this.冷.记(id, g, !inside); if (晚?.length) this.等光来(id, p, g, 晚, 求).catch((e) => console.warn('光影图没补上', id, e)); if (inside) return;
    this.pk.hideFirstFor(p); const x = this.外景; g.visible = !(id === 'out_far' && x?.old === g); if (x?.look) { const n = performance.now(); x.shotAt = n + 300; x.look.near.dirty = true; x.look.lawnAt = n + 900; } // 露面了：整园的影子、草坪图照着它重拍一次
  }
  /** 拼的时候才挂上来的钩子（外景、屋里亮装得晚）：那时这包不在名单上，它们自己扫不到。露面前补叫一遍，叫过的不再叫 */
  补钩(id, g) { const 过 = 钩过.get(g), p = this.pk.byId[id]; if (!过 || !p || this.disposed) return; for (const h of [...this.hooks]) if (!过.has(h)) { 过.add(h); try { h(id, p, g); } catch (e) { console.warn('补叫钩子没成', id, e); } } }
  光址(l) { return [l.files, l.lamp?.files].map((f) => f && (f[this.pk.tier] || f.m || f.d)); }
  /** 包一到就去要它的光影图，日光、灯光两层一起要，不等拼好 */
  先要光(p) { const T = this.pk.lightmapTex, K = this.ktx2; if (!K || !p.lightmaps?.length) return; for (const l of this.sceneDef.lightmaps || []) if (p.lightmaps.includes(l.id)) for (const u of this.光址(l)) if (u) T[u] ||= new Promise((ok) => K.load(u, ok, undefined, () => ok(null))); }
  /** 光影图晚到的：墙已经照平亮的样子露面了。在活计的队外头等（队里一直有活，省力就不降清晰度了），日光、灯光两层都到了，屋又露着，才排进队里换上。
   *  等满 60 秒还没齐的，日光那层到了就先贴日光；一层都没到的不占队，几时到齐几时贴。走远收起来的屋先不贴，回来再贴；墙板还没露面的也先不贴 */
  async 等光来(id, p, g, 件, 求) {
    const T = this.pk.lightmapTex, 睡 = (ms) => new Promise((r) => setTimeout(r, ms)), 没了 = () => this.disposed || !g.parent, 空着 = () => (!g.visible && (this.空?.has(g) || this.pk.groups[id] !== g)) || this.板欠(p, g);
    let 余 = (this.sceneDef.lightmaps || []).filter((l) => p.lightmaps.includes(l.id)).map((l) => { const q = { id: l.id }, [日, 灯] = this.光址(l).map((u) => u && T[u]); Promise.resolve(日).then(() => { q.日 = true; }); q.等 = Promise.all([日, 灯]).then(() => { q.齐 = true; }); return q; });
    await Promise.race([Promise.all(余.map((q) => q.等)), 睡(60000)]);
    for (let 头 = true; 余.length; 头 = false) {
      const 贴 = 余.filter((q) => q.齐 || (头 && q.日)), 盒 = { p: { id, lightmaps: 贴.map((q) => q.id) } }; 余 = 余.filter((q) => !贴.includes(q));
      while (贴.length) { while (!没了() && 空着()) await 睡(g.visible ? 150 : 500); if (没了()) return; if (await this.活.加(`光${id}`, this.补光(盒, g, 件, 求, 没了, 空着), () => this.急(p) + 0.3)) break; }
      if (余.length) await Promise.race(余.map((q) => q.等)); if (没了()) return;
    }
  }
  /** 队里只做三步：在后台配好料；编好、传好；再一次换上。换之前屋又收起来了就不换，回 false，下回再来 */
  *补光(盒, g, 件, 求, 没了, 空着) {
    const 换 = (盒.换 ||= yield Promise.resolve().then(() => this.配光(盒.p, g, 件, 求)).catch((e) => console.warn('光影图没配成', e))); if (!换?.length) return true;
    try { const L = 换.map(([o, m]) => Object.create(o, { material: { value: m }, children: { value: [] }, visible: { value: true } })); yield* this.冷.热({ children: L, traverse: (f) => L.forEach(f) }, 3, { 外: true, 止: 空着 }); } catch (e) { console.warn('没热成，直接换', e); } if (没了()) return true; if (空着()) return false;
    this.亮到位(); for (const [o, m] of 换) o.material = m; return true;
  }
  /** 换回没配两面、没分用法以前的料，照早到时的老路贴一遍光，记下配好的料，再把现在的料放回去。全在一口气里做完，中间不会画出去 */
  async 配光(p, g, 件, 求) {
    const 组 = new Map(), L = 件.map(([o, m]) => { const G = o.geometry, 旧 = o.material; if (Array.isArray(旧) && !Array.isArray(m) && !组.has(G)) { 组.set(G, G.groups); G.groups = []; } o.material = m; return { o, m, 旧 }; }), 换 = [];
    try { this.贴光(p, g); for (let i = 0; i < 8; i++) await null; const 新 = L.filter((q) => q.o.material !== q.m), 群 = { children: 新.map((q) => q.o), traverse(f) { for (const q of 新) f(q.o); } }; 排号(群, g.userData.到, 求); 一料一法(群); 分两面(群); for (const q of 新) 换.push([q.o, q.o.material]); }
    finally { for (const q of L) q.o.material = q.旧; for (const [G, a] of 组) G.groups = a; } return 换;
  }
  /** 灯光那层不用从暗慢慢亮起：贴上就是亮的 */
  亮到位() { const S = this.屋里亮?.灯来; for (const q of S || []) { q.uIn.value = 1; S.delete(q); } }
  /** 名单上的屋，挡着黑墙的墙板还没露面、又还会来（排着要、在路上、收在盘里）：墙先不贴光，照平亮的样子，不然黑先露出来。墙自己没露面时也算，反正没人看见。墙板下坏过，最多再等 20 秒 */
  板欠(p, g) { if (p.kind !== 'shell' || !挡墙.has(p.room)) return false; const id = `furn_${p.room}`, q = this.pk.byId[id]; if (g.visible) g.userData.露起 ||= performance.now(); return this.冷.有(id) || (!!q && !this.pk.groups[id] && (q.failAt ? !(performance.now() - g.userData.露起 > 20000) : !g.visible || !!this.pk.pending[id] || !!this.要着?.has(id))); } // 收在盘里的，名单上也写着 failAt，得先问盘。真下坏过的还会重来：墙露面后头 20 秒接着等，到点照贴
  /** 这一包要的光影图都到了没有 */
  光齐(p) { const T = this.pk.lightmapTex; return Promise.all((this.sceneDef.lightmaps || []).filter((l) => p.lightmaps.includes(l.id)).flatMap((l) => this.光址(l).map((u) => u && T[u]))); }
  /** 光影图的数据丢了：照原来的网址再下一回，装回同一张图里，用着它的料都不用换 */
  async 救(t) { for (const [u, p] of Object.entries(this.pk.lightmapTex)) if ((await Promise.race([p, null])) === t) { /* 还没回来的先跳过，别卡在它那儿 */ const n = await new Promise((ok) => this.ktx2.load(u, ok, undefined, () => ok(null))); if (!n?.mipmaps?.length) return false; t.mipmaps = n.mipmaps; t.needsUpdate = true; return true; } return null; }
  /** 会动的件自己里头也合一合：一只动物、一扇门尽量只画一两次；记下来，离远了就不画 */
  *tidy(id, g) {
    const own = []; const find = (o) => { if (o !== g && this.keepNames.has(o.name)) { own.push(o); return; } for (const c of o.children) find(c); }; find(g);
    for (let i = 0; i < own.length; i++) { const o = own[i]; if (!o.isMesh || !o.children.length) continue; // 自己有网格又带着孩子的（大铁门）：外面套一层同名的筐，才好合
      const h = new THREE.Object3D(); h.name = o.name; h.userData = o.userData; h.position.copy(o.position); h.quaternion.copy(o.quaternion); h.scale.copy(o.scale); o.parent.add(h); while (o.children.length) h.add(o.children[0]); o.name += '_身'; o.userData = {}; o.position.set(0, 0, 0); o.quaternion.identity(); o.scale.set(1, 1, 1); h.add(o); h.updateMatrixWorld(true); own[i] = h; }
    const 里头 = new Set(); // 会动的件里头还有会动的（电梯轿厢里的门）：外面照样并，里头的单独再并，不另算一件
    for (const o of own) { yield; let sk = false, inner = false, n = 0; o.traverse((q) => { if (q.isSkinnedMesh) sk = true; if (q !== o && this.keepNames.has(q.name)) inner = true; if (q.isMesh) n++; }); if (inner && !sk && !o.isMesh) o.traverse((q) => { if (q !== o && this.keepNames.has(q.name) && !里头.has(q)) { 里头.add(q); own.push(q); } }); const far = /鱼|fish|koi/i.test(o.name) ? 26 : /门|LEAF|DOOR/.test(o.name) ? 60 : /COASTER|摩天轮|木马/.test(o.name) ? 160 : 70;
      if (!sk && n > 1 && !o.isMesh) yield* 合并慢(o, { keep: (q) => inner && q !== o && this.keepNames.has(q.name), alive: () => inner, lite: this.T.light === 'lite' || INT.has(this.pk.byId[id].kind), 金: INT.has(this.pk.byId[id].kind), material: (b) => this.material(b, INT.has(this.pk.byId[id].kind)) }, null); else if (!sk) o.traverse((q) => { if (q.isMesh && !Array.isArray(q.material)) q.material = this.material({ m: q.material, plain: false, col: q.material.vertexColors, uv1: false }, INT.has(this.pk.byId[id].kind)); }); if (里头.has(o)) continue; const m = { o, far, pkg: g, p: new THREE.Vector3() }; if (!sk) { o.updateWorldMatrix(true, true); const b = new THREE.Box3().setFromObject(o); if (!b.isEmpty()) m.c = o.worldToLocal(b.getCenter(new THREE.Vector3())); } /* 压过的包里，件的原点常常不在件上，远近要看真正的中心 */ (this.movers ||= []).push(m); }
    g.traverse((q) => { if (q.isSkinnedMesh) { q.frustumCulled = true; (this.movers ||= []).push({ o: q, far: 60, pkg: g, p: new THREE.Vector3(), skin: true }); } });
  }
  cullMovers(p) { for (const m of this.movers || []) { if (!m.pkg.visible) continue; if (m.c) { m.o.updateWorldMatrix(true, false); m.p.copy(m.c).applyMatrix4(m.o.matrixWorld); } else m.o.getWorldPosition(m.p); const d = Math.hypot(m.p.x - p.x, m.p.z - p.z, (m.p.y - p.y) * 0.5); m.o.visible = d < m.far; } }
  /** 材质换成省的：屋里只用烘好的光（不算灯），屋外用最便宜的漫反射 */
  material(b, inside) {
    const m = b.m, lite = this.T.light === 'lite', key = `${b.摞 ? b.摞.uuid : b.图 ? b.图 : b.plain ? `纯${m.side}${lite || inside ? '' : `${m.metalness > 0.5}${m.roughness < 0.45}`}` : m.uuid}|${inside}|${b.uv1}`; let q = this.matCache.get(key); if (q) return q;
    if (m.colorWrite === false) return m;
    if (!lite && !inside) { if (b.plain) q = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: m.roughness, metalness: Math.min(m.metalness, 0.6), side: m.side }); else { q = m; } }
    else {
      const c = { side: m.side, transparent: m.transparent, opacity: m.opacity, alphaTest: m.alphaTest, depthWrite: m.depthWrite, vertexColors: b.col };
      q = inside ? new THREE.MeshBasicMaterial(c) : new THREE.MeshLambertMaterial(c);
      if (!b.plain) { if (!b.图) q.color.copy(m.color); q.map = b.摞 ? null : m.map || null; if (m.emissive && !inside) { q.emissive.copy(m.emissive); q.emissiveIntensity = Math.min(1, m.emissiveIntensity); q.emissiveMap = m.emissiveMap; } else if (inside && m.emissive && m.emissive.r + m.emissive.g + m.emissive.b > 0.3) { q.color.copy(m.emissive); q.toneMapped = false; } }
    }
    q.name = b.图 ? '合料_图' : m.name; dress(q, b.col, b.摞); this.matCache.set(key, q); return q;
  }
  addClips(root, clips) { const T = (root.userData.tracks ||= new Set()); for (const c of clips) for (const k of c.tracks) T.add(k.name.replace(/\.[^.]+$/, '')); const mx = new THREE.AnimationMixer(root); clips.forEach((c, i) => { const a = mx.clipAction(c); a.play(); a.time = ((i * 0.618) % 1) * c.duration; }); (this.mixers ||= []).push({ mx, root }); }
  pickNightLights() {}
  // ---------- 加载、只画看得见的 ----------
  async loadOutdoor(x, z, onP) { const ids = this.pk.idleOrder([x, -z]).filter((id) => !id.startsWith('shell_') && !id.startsWith('furn_')); await this.pk.loadMany([...ids, 'out_far'].filter((v, i, a) => this.pk.byId[v] && a.indexOf(v) === i), (d, t) => onP?.(d / t)); await Promise.all([...ids, 'out_far'].map((id) => this.pk.pending[id]?.catch?.(() => {}))); if (['facade', 'out_s', 'out_w', 'out_n', 'out_nw'].every((k) => this.pk.groups[k])) { const f = this.pk.groups.first; f?.traverse((o) => { const G = o.geometry; if (!G) return; G.dispose(); if (放内存 && G.userData.可放) { for (const a of [...Object.values(G.attributes), G.index]) if (a) a.array = new a.array.constructor(0); } }); f?.removeFromParent(); } } // 首屏那份用完了，从显卡上放掉（放内存开着时，网页里也不留）
  /** 半秒一次：离得近的房间下载、显示，远的藏起来 */
  stream(p, cam) {
    this.站 = p; if (this.装着?.size) this.排院(); const lv = levelAt(p.y), x = p.x, y = -p.z, R = this.T.room, 冷 = this.冷, inB = this.rooms.some((r) => dPoly(x, y, r.poly) < 0.5); this.楼里 = inB; this.inside = this.rooms.find((r) => r.level === lv && dPoly(x, y, r.poly) === 0) || null; const want = [];
    for (const r of this.rooms) {
      const d = dPoly(x, y, r.poly), tall = /HALL|GALLERY|PAVILION/.test(r.id) && d < 7 && inB, near = (r.level === lv && d < (inB ? R : 5)) || tall; const show = near && d < (inB ? R : 5);
      for (const k of ['shell_', 'furn_']) { const id = k + r.id, g = this.pk.groups[id]; if (冷.有(id)) { if (near || (r.level === lv && d < (inB ? R + 5 : 8)) || r.id === this.要去) 冷.化(id, d < 6 || r.id === this.要去 ? 0 : 1); } else if (g) g.visible = show && !(k === 'shell_' && 挡墙.has(r.id) && 冷.有(`furn_${r.id}`)); /* 墙板还收在盘里：等它一起露面，不然黑墙先露出来 */ else if (near && this.pk.byId[id] && !this.pk.pending[id] && !(this.pk.byId[id].failAt > performance.now() - 5000)) want.push([d + (k === 'furn_' ? 1.5 : 0), id]); }
    }
    want.sort((a, b) => a[0] - b[0]); this.要着 = new Set(want.map((q) => q[1])); const busy = Object.keys(this.pk.pending).filter((k) => !this.装着?.has(k) && !/^(out_|facade)/.test(k)).length; /* 只数真在下的屋子：排队等拼的不占位子；院子外墙个头大、下得久，也不占，不然进了门屋里要等它们 */ for (const [, id] of want.slice(0, Math.max(0, 3 - busy))) this.pk.load(id).catch(() => {});
    this.wanting = want.length; this.cullMovers(p); void cam; if (this.眼) this.眼.理(true); else if (少画 && !this.取 && !want.length && performance.now() > (this.取时 ||= performance.now() + 3000)) this.取 = (this.T.pkg === 'm' ? import('./当下判-手机.js') : import('./当下判-电脑.js')).then((k) => { if (!this.disposed) this.眼 = new k.看景(this); }).catch(() => { setTimeout(() => { this.取 = null; }, 20000); }); // 表有 300 KB：进了门、近处都到了再下；没到之前全画
    this.预装(p); this.放(p); const N = this.外景?.look?.near; if (N?.top && !N.只认包) { N.只认包 = true; const 拍 = N.top, me = this; N.top = function (...a) { const 在 = new Set(Object.values(me.pk.groups)), 收 = me.root.children.filter((o) => o.visible && !在.has(o)); for (const o of 收) o.visible = false; try { return 拍.apply(this, a); } finally { for (const o of 收) o.visible = true; } }; } // 草坪底图只照模型包：玩法后来添的件不用照。以前院子到得晚时会拿它们的真料去照，一下多编一百多份画法，停三秒多
  }
  /** 人还在屋外、外面都装完、搬活的队空着：浏览器里存着的，先把门厅、大厅、二楼回廊的墙装好，藏着不画，进门就露。一次一件；没存着的不上网要。离门厅 50 米外不守，照常收走 */
  预装(p) {
    const pk = this.pk, 门 = this.rooms.find((r) => r.id === 'F1_FOYER'), d = 门 ? dPoly(p.x, -p.z, 门.poly) : 99; this.守 = !this.楼里 && d < (this.守 ? 50 : 45);
    if (!this.守 || !this.直取 || this.wanting || this.活.列.length || Object.keys(pk.pending).length || !['facade', 'out_s', 'out_w', 'out_n', 'out_nw', 'out_far'].every((k) => pk.groups[k])) return; const 有 = (this.手里 ||= new Map());
    for (const id of 先墙) {
      if (pk.groups[id] || !pk.byId[id] || pk.byId[id].failAt > performance.now() - 5000 && !this.冷.有(id)) continue; if (this.冷.有(id)) { this.冷.化(id, 1); return; }
      if (!有.has(id)) { 有.set(id, 0); const u = new URL(pk.url(pk.byId[id]), location.href).href, 问 = (x) => this.直取(x, { cache: 'only-if-cached', mode: 'same-origin' }).then((r) => { r.body?.cancel?.(); return r.ok; }, () => false); 问(u).then(async (k) => { 有.set(id, k || (await 问(`${u}.0.seg`)) ? 1 : -1); }); return; }
      if (有.get(id) === 0) return; if (有.get(id) === 1) { pk.load(id).catch(() => {}); return; }
    }
  }
  /** 走远的房间放掉：藏了 20 秒以上、又不挨着现在这间的，显卡上的形和没人在用的图放掉；网页里那份早存进盘里了，也放掉。走回来还差五米就去取，传好了才露面。两秒看一次，一次只放一间 */
  放(p) {
    const t = performance.now(), 藏 = (this.藏 ||= new Map()), 空 = (this.空 ||= new Set()), 组 = (r) => ['shell_', 'furn_'].map((k) => this.pk.groups[k + r.id]).filter(Boolean);
    for (const r of this.rooms) for (const g of 组(r)) if (g.visible) 藏.delete(g); else if (!藏.has(g)) 藏.set(g, t);
    if (t < (this.放时 || 0)) return; this.放时 = t + 2000; const 久 = this.放久 ?? 20000, 邻 = this.inside && this.挨着(this.inside);
    for (const r of this.rooms) {
      if (放内存 && ['shell_', 'furn_'].some((k) => this.pk.pending[k + r.id] || this.装着?.has(k + r.id) || this.要存?.has(k + r.id))) continue; // 另一半还在下、还在拼，或者还没写进盘：等它好了一起放
      if (r === this.inside || r.id === this.要去 || 邻?.has(r) || dPoly(p.x, -p.z, r.poly) < this.T.room + (放内存 ? 6 : 4)) continue; const L = 组(r).filter((g) => t - (藏.get(g) ?? t) > 久 && !(this.守 && 先墙.includes(g.userData.pkg))); if (!L.length) continue; const N = L.filter((g) => !空.has(g));
      const 收 = (o, S) => { if (空.has(o)) return; if (o.isMesh || o.isPoints || o.isLine) { S.add(o.geometry); for (const m of [].concat(o.material)) if (m) 图们(m, 摞图, S); } for (const c of o.children) 收(c, S); };
      if (N.length) { const 我 = new Set(), 用 = new Set(); for (const g of N) { 收(g, 我); 空.add(g); } 收(this.scene, 用); for (const q of 我) if (!用.has(q) && this.冷.能放(q)) q.dispose(); }
      let 动 = N.length > 0; for (const k of ['shell_', 'furn_']) { const g = this.pk.groups[k + r.id]; if (g && 空.has(g) && this.冷.冻(k + r.id)) 动 = true; } if (动) return;
    }
    for (const [id, e] of this.冷.册) if (!e.冻 && t - (e.补 || 0) > 15000 && e.g.visible) { e.补 = t; if (this.冷.欠(id)) { this.存(id); return; } } // 先糊后清的图换清楚了，补存一回
  }
  /** 同一层和这间挨着的（隔一堵墙）：一抬脚就到，不放。楼上楼下的照放，走上去要好几秒 */
  挨着(a) { let S = (this.邻表 ||= new Map()).get(a); if (!S) { const 近 = (m, n) => m.poly.some(([x, y]) => dPoly(x, y, n.poly) < 1.2); S = new Set(this.rooms.filter((b) => b !== a && b.level === a.level && (近(a, b) || 近(b, a)))); this.邻表.set(a, S); } return S; }
  resize(w, h) { this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.updateProjectionMatrix(); }
  update(dt, focus) {
    this.anims?.update(dt); if (this.mixers) for (const m of this.mixers) { m.欠 = Math.min(600, (m.欠 || 0) + dt); if (m.root.visible && m.root.position && (!this.眼 || this.眼.露(m.root))) { m.mx.update(m.欠); m.欠 = 0; } } // 看不见的先停着，露面时一次补上
    const k = this.inside ? 1 : 0; this.keyK = (this.keyK ?? k) + (k - (this.keyK ?? k)) * Math.min(1, dt * 4); KEY.value.set(1, 0.95, 0.88).multiplyScalar(0.22 + 0.95 * this.keyK); // 跟着人走的柔光：进屋慢慢亮起来
    this.sky.position.copy(this.camera.position); this.sun.target.position.set(focus.x, focus.y, focus.z); this.sun.position.set(focus.x - 60, focus.y + 90, focus.z + 50);
  }
  请刷新() { if (this.disposed || this.请) return; const b = (this.请 = document.createElement('button')); b.type = 'button'; b.textContent = '画面停住了，点这里重新打开'; b.style.cssText = 'position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:99999;padding:16px 24px;border:0;border-radius:16px;background:#fff;color:#333;font:600 18px/1.4 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.35)'; b.onclick = () => location.reload(); document.body.append(b); }
  /** 告诉着色器小人在哪，挡着它的东西就变半透 */
  whoAt(x, y, z, on) { const c = this.camera; c.updateMatrixWorld(); const e = c.matrixWorldInverse.elements, Y = y + 0.6; WHO.value.set(e[0] * x + e[4] * Y + e[8] * z + e[12], e[1] * x + e[5] * Y + e[9] * z + e[13], e[2] * x + e[6] * Y + e[10] * z + e[14], on); FOOT.value = y; }
  /** 人和镜头这一帧都没动 */
  没动() { const a = [...this.camera.matrixWorld.elements, ...WHO.value.toArray()], b = this.上帧; this.上帧 = a; return !!b && a.every((v, i) => Math.abs(v - b[i]) < 2e-3); }
  /** 每帧画完以后干一小会儿搬运的活 */
  先编(ms) { return 先编(this.renderer, this.camera, this.scene, ms).catch((e) => console.warn('没能先编', e)); }
  忙(ms) { const 别的 = performance.now() - (this.忙完 || 0); this.活.帧 = performance.now(); this.活.画着 = true; { const p = this.站, q = (this.刚在 ||= { x: 0, y: 0, z: 0 }); if (p && Math.abs(p.x - q.x) + Math.abs(p.y - q.y) + Math.abs(p.z - q.z) > 0.01) { q.x = p.x; q.y = p.y; q.z = p.z; this.动时 = this.活.帧; } } if (this.断) return; let 院 = false; for (const id of this.装着 || []) if (!INT.has(this.pk.byId[id]?.kind)) 院 = true; const 急 = 院 || this.活.有急, 多 = 急 && 别的 > 30 && this.没动() ? Math.min(别的 * 2, 150 - 别的, 90) : 0; this.活.干(急 ? Math.max(ms, 多, 院 ? 18 : 12) : ms); this.忙完 = performance.now(); } // 院子、外墙还没拼齐时多给一点，别比以前晚到。慢手机一帧光画就要几十毫秒，18 只占一小份：人站着没动时照别的活花的两倍给，一帧合起来约 0.15 秒；一动就回到 18
  render() { if (this.断) return; this.眼?.理(); if (this.空?.size) for (const g of this.空) if (g.visible) this.空.delete(g); /* 又露出来的，下回还能再放 */ this.renderer.info.reset(); this.renderer.render(this.scene, this.camera); }
  dispose() { this.disposed = true; this.冷.dispose(); this.anims?.dispose(); this.ktx2?.dispose(); this.scene.traverse((o) => { o.geometry?.dispose?.(); if (o.material) [].concat(o.material).forEach((m) => { m.map?.dispose?.(); m.dispose?.(); }); }); this.renderer.dispose(); }
}

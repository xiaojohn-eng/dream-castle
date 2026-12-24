// 新到的包分许多帧拼好、备好画法、传给显卡，画面不停；传完了，网页里那份就放掉，存进浏览器的盘里，要用再取。
// 画出来的一点不变：还是那些形、那些图、那些料，只是什么时候搬、放在哪不一样。
// 世界.js 用：this.活 = new 活计(); this.冷 = new 冷藏(this);   游戏.js 每帧画完叫一次 世界.忙(毫秒)。
import * as THREE from 'three';

const now = () => performance.now(), 睡 = (ms) => new Promise((r) => setTimeout(r, ms));
/** 活里 yield 它：这一帧就干到这儿 */
export const 下一帧 = Symbol('下一帧');

// ---------- 排着队慢慢干的活 ----------
export class 活计 {
  constructor() { this.列 = []; this.帧 = now(); /* 上回有人每帧来叫是什么时候 */ this.表 = 0; this.号 = 0; this.账 = { 件: 0, 最长: 0 }; }
  /** gen：写成 function* 的活；急：数越小越先，可以是现问的函数。做完回它 return 的 */
  加(名, gen, 急 = 5) { return new Promise((ok, no) => { this.列.push({ 名, gen, 急, ok, no, 等: false, 回: undefined, 号: this.号++ }); this.看门(); }); }
  级(j) { return typeof j.急 === 'function' ? j.急() : j.急; }
  挑() { let a = null, k = 1e9; for (const j of this.列) if (!j.等) { const v = this.级(j) + j.号 * 1e-6; if (v < k) { k = v; a = j; } } return a; }
  /** 有没有马上要的（人就站在那间、门口） */
  get 有急() { return this.列.some((j) => !j.等 && this.级(j) < 1); }
  干(ms) {
    const t0 = now(); let j = this.挑();
    while (j) {
      const t = now(); let r; try { r = j.gen.next(j.回); } catch (e) { this.列.splice(this.列.indexOf(j), 1); j.no(e); j = this.挑(); continue; } j.回 = undefined; const d = now() - t; if (d > this.账.最长) { this.账.最长 = Math.round(d); this.账.谁 = j.名; }
      if (r.done) { this.列.splice(this.列.indexOf(j), 1); this.账.件++; j.ok(r.value); j = this.挑(); }
      else if (r.value === 下一帧) return;
      else if (typeof r.value?.then === 'function') { const q = j; q.等 = true; r.value.then((v) => { q.回 = v; }, () => {}).then(() => { q.等 = false; this.看门(); }); j = this.挑(); }
      if (now() - t0 > ms) return;
    }
  }
  /** 还没开始画、切到后台时，没人每帧来叫：自己慢慢干 */
  看门() { if (this.表 || !this.列.length) return; const 久 = this.画着 && !document.hidden ? 700 : 150, 没人 = now() - this.帧 > 久; /* 已经画起来了，一帧慢一点别当成没人来叫，不然慢上加慢 */ this.表 = setTimeout(() => { this.表 = 0; if (now() - this.帧 > 久) this.干(30); this.看门(); }, 没人 ? 8 : 40); }
}

// ---------- 先备好画法、先传给显卡 ----------
const 编过 = new WeakSet(), 形在 = new WeakSet(), 听着 = new WeakSet(), 空8 = new Uint8Array(0);
const 上了 = (G) => { 形在.add(G); if (!听着.has(G)) { 听着.add(G); G.addEventListener('dispose', () => 形在.delete(G)); } };
/** 这份形、这张图现在在不在显卡上。图问三维库自己的账：换过、断过、放过都算得准 */
const 在卡 = (r, q) => { if (!q.isTexture) return 形在.has(q); if (!r.properties.has(q)) return false; const a = r.properties.get(q); return !!a.__webglInit && a.__version === q.version; };
/** 一张料用着哪些图。摞：世界.js 那张「哪种料用着哪一摞」的单子 */
export const 图们 = (m, 摞, S) => { for (let q = m; q && Object.hasOwn(q, 'uuid'); q = Object.getPrototypeOf(q)) { const a = 摞.get(q); if (a) S.add(a); for (const v of Object.values(q)) if (v?.isTexture && !v.isRenderTargetTexture) S.add(v); } return S; }; // 影子料自己身上没有图，图在它照着的那个料上，要一层层往上问
/** 几张图合着用一份料的（抄出来的、先糊后清时一起换的），各拿各的单子：这张放掉了，别的那张还在，不会传个空的上去变成黑的 */
const 自己的 = new WeakMap(), 分家 = (t) => { if (自己的.get(t) !== t.mipmaps) { t.mipmaps = t.mipmaps.map((m) => ({ ...m })); 自己的.set(t, t.mipmaps); } return t.mipmaps; };
const 料们 = (o) => [].concat(o.material || []);
const 倒空了 = (q) => (q.isTexture ? !!q.isCompressedTexture && !!q.mipmaps?.length && q.mipmaps.some((m) => !m.data?.length) : !!q.userData.可放 && [...Object.values(q.attributes), q.index].some((a) => a && a.count > 0 && !a.array.length)); // 网页里那份已经收进盘里了：这会儿传上去就是空的
const 多大 = (G) => { let n = G.index?.array?.byteLength || 0; for (const a of Object.values(G.attributes)) n += a.array?.byteLength || 0; return n / (G.userData.共?.块 || 1); }; // 几块合用一份的，摊开算
let 台 = null;
/** 把几份形传给显卡：在一个点大的地方各画一个三角，谁也看不见 */
function 传形(r, L) {
  台 ||= (() => { const s = new THREE.Scene(), c = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), t = new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false }); s.overrideMaterial = new THREE.MeshBasicMaterial({ colorWrite: false, depthTest: false, depthWrite: false }); s.matrixAutoUpdate = false; return { s, c, t }; })();
  const { s, c, t } = 台, 旧 = L.map((G) => [G.drawRange.start, G.drawRange.count]); for (const G of L) { G.setDrawRange(0, 3); const m = new THREE.Mesh(G, s.overrideMaterial); m.frustumCulled = false; m.matrixAutoUpdate = false; s.add(m); }
  const rt = r.getRenderTarget(), au = r.shadowMap.autoUpdate, nu = r.shadowMap.needsUpdate; r.shadowMap.autoUpdate = r.shadowMap.needsUpdate = false;
  try { r.setRenderTarget(t); r.render(s, c); for (const G of L) 上了(G); } finally { r.setRenderTarget(rt); r.shadowMap.autoUpdate = au; r.shadowMap.needsUpdate = nu; L.forEach((G, i) => G.setDrawRange(...旧[i])); s.clear(); }
}
const 问过 = new WeakSet();
/** 几件的画法一起交给显卡在后台编。灯只找一遍：三维库自己的办法是每编一次就把全城堡走一遍 */
function 备画法(r, L, c, s) {
  const 灯 = []; s.traverseVisible((o) => { if (o.isLight) 灯.push(o); }); const 假 = { traverse(f) { for (const o of L) f(o); }, traverseVisible() {} };
  s.traverseVisible = (f) => 灯.forEach(f); try { return r.compileAsync(假, c, s); } finally { delete s.traverseVisible; }
}
/** 解包放到后台线程去做。开不了、被拦了、八秒没回话，就照旧在这儿解，以后也不再找它。解出来的一字节不差 */
export function 解包(M, 几) {
  let 开 = false; try { M.useWorkers(几); 开 = true; } catch { /* 没有后台线程 */ }
  return { supported: M.supported, ready: M.ready, async decodeGltfBufferAsync(n, 宽, 源, 法, 滤) {
    if (开) { let 表; const r = await Promise.race([M.decodeGltfBufferAsync(n, 宽, 源, 法, 滤).catch(() => null), new Promise((q) => { 表 = setTimeout(q, 8000, null); })]); clearTimeout(表); if (r) return r; 开 = false; console.warn('后台解包没回话，改在这儿解'); }
    await M.ready; const t = new Uint8Array(n * 宽); M.decodeGltfBuffer(t, n, 宽, 源, 法, 滤); return t; } };
}
/** 揭幕以前：看得见的东西，画法先请显卡在后台编，编好、问好了再揭幕，头一帧就不用停下来等。最多等 ms 毫秒 */
export async function 先编(r, c, s, ms) {
  const 止 = now() + ms, 过 = new Set(), L = [], 等 = []; s.traverseVisible((o) => { if (!(o.isMesh || o.isPoints || o.isLine || o.isSprite) || !o.material) return; const M = 料们(o), k = M.map((m) => `${m.uuid}${o.isSkinnedMesh ? 's' : ''}${o.isInstancedMesh ? 'i' : ''}${o.receiveShadow ? 'r' : ''}`).join(); if (!过.has(k)) { 过.add(k); L.push(o); } });
  for (let i = 0; i < L.length && now() < 止; i += 6) { 等.push(备画法(r, L.slice(i, i + 6), c, s)); await 睡(0); } await Promise.race([Promise.all(等), 睡(Math.max(0, 止 - now()))]);
  let t = now(); for (const o of L) for (const m of 料们(o)) { const q = r.properties.get(m).currentProgram; if (!q || 问过.has(q) || !q.isReady()) continue; 问过.add(q); q.getUniforms(); q.getAttributes(); if (now() - t > 12) { if (now() > 止) return L.length; await 睡(0); t = now(); } } return L.length;
}
// 兆：一帧最多传这么多
/** 一包东西露面以前：画法在后台编好，图和形分几帧传完 */
export function* 热身(w, g, 摞, 兆 = 3) {
  const 一帧 = 兆 << 20;
  const r = w.renderer, L = [], T = new Set(), F = new Set(), 等 = []; const 走 = (o) => { if (!o.visible) return; if (o.isMesh || o.isPoints || o.isLine) L.push(o); for (const c of o.children) 走(c); }; for (const c of g.children) 走(c); /* 藏着不画的不管 */
  const 要 = []; for (const o of L) { let 新 = false; for (const m of 料们(o)) { 图们(m, 摞, T); if (!编过.has(m)) { 编过.add(m); 新 = true; } } if (新) 要.push(o); } yield;
  for (let i = 0; i < 要.length; i += 3) { 等.push(备画法(r, 要.slice(i, i + 3), w.camera, w.scene)); yield; }
  let n = 0; for (const t of T) { if (!(t.version > 0) || 在卡(r, t) || 倒空了(t)) continue; r.initTexture(t); n += t.mipmaps?.reduce?.((a, m) => a + (m.data?.byteLength || 0), 0) || 1 << 19; if (n > 一帧) { n = 0; yield 下一帧; } else yield; }
  let 批 = []; n = 0; for (const o of L) { const G = o.geometry; if (!G?.attributes?.position || F.has(G) || 形在.has(G) || 倒空了(G) || !(G.userData.可放 || 多大(G) > 50000)) continue; F.add(G); if (!G.boundingSphere) { G.computeBoundingSphere(); yield; } if (G.userData.可放 && !G.boundingBox) { G.computeBoundingBox(); yield; } if (倒空了(G)) continue; 批.push(G); n += 多大(G); if (n > 一帧 || 批.length > 40) { 传形(r, 批); 批 = []; n = 0; yield 下一帧; } }
  if (批.length) { 传形(r, 批); yield; }
  if (!等.length) return; yield Promise.race([Promise.all(等), 睡(4000)]);
  for (const o of 要) for (const m of 料们(o)) { const q = r.properties.get(m).currentProgram; if (q && !问过.has(q) && q.isReady()) { 问过.add(q); q.getUniforms(); q.getAttributes(); yield; } } // 头一回问显卡「这份画法有哪些数要填」会停一下，也先问好
}

// ---------- 网页里那份：存进盘里，传给显卡以后就放掉 ----------
const 头 = 'castle-冷-';
/** 放内存的总开关。默认关：形和图都留在网页里，和以前一样，浏览器的盘也不开。自测时网址加 &mem=1 才开 */
export const 放内存 = !/[?&]mem=0(&|$)/.test(globalThis.location?.search || '');
export class 冷藏 {
  constructor(w, 摞) {
    this.w = w; this.摞 = 摞; this.册 = new Map(); this.归 = new WeakMap(); this.放过 = new WeakSet(); this.占着 = new WeakSet(); this.留 = new WeakSet(); this.救着 = new Map(); this.写着 = 0; /* 有几包真在写盘 */ this.n = 0; this.账 = { 存: 0, 取: 0, 存字: 0, 冻: 0, 坏: 0, 赎: 0, 空传: 0, 救: 0 }; this.名 = `${头}${Date.now().toString(36)}-${Math.floor(Math.random() * 1e9).toString(36)}`; this.好 = false;
    this.开 = !放内存 || typeof caches === 'undefined' ? null : (async () => { try { this.占(); await this.扫(); this.柜 = await caches.open(this.名); this.好 = true; } catch (e) { console.warn('盘里存不了，照旧留在内存里', e?.name || e); } })();
  }
  /** 这一页开着就占着自己的名字；别的页关掉以后留下的，下回开门时扫掉 */
  占() { this.还 = null; navigator.locks?.request?.(this.名, () => new Promise((r) => { this.还 = r; })).catch(() => {}); }
  async 扫() { const L = (await caches.keys()).filter((k) => k.startsWith(头) && k !== this.名); if (!L.length) return; const 开着 = navigator.locks?.query ? new Set((await navigator.locks.query()).held.map((q) => q.name)) : null; for (const k of L) if (开着 ? !开着.has(k) : Date.now() - parseInt(k.slice(头.length), 36) > 6 * 36e5) await caches.delete(k); }
  /** 这一包里哪些能放：自己拼出来的形、压过的图。先糊后清的图还没换清楚时不算 */
  *货(g) { const S = new Set(); g.traverse((o) => { if (o.geometry?.userData.可放) S.add(o.geometry); for (const m of 料们(o)) for (const t of 图们(m, this.摞, new Set())) if (t.isCompressedTexture && !t.userData.糊 && !t.userData.换 && t.mipmaps?.length && !this.留.has(t)) S.add(t); }); yield* S; }
  /** 拆成一条条数组：怎么取、怎么放回去 */
  条(q) { return q.isTexture ? 分家(q).map((m) => [() => m.data, (a) => { m.data = a; }]) : [...Object.values(q.attributes), q.index].filter(Boolean).map((a) => [() => a.array, (v) => { a.array = v; }]); }
  /** 不存：院子、外墙一直画着，不用再取，传给显卡就放掉，不往盘里写 */
  记(id, g, 不存 = false) { if (!放内存) return; /* 册子空着，下面的存、冻、化、欠就都不做事 */ this.册.set(id, { id, g, 冻: false, 化: null, 不存 }); }
  /** 存一包：只存已经在显卡上的，存好了马上放掉网页里那份 */
  *存(id) {
    const e = this.册.get(id); if (!e) return; if (e.不存) { for (const q of [...this.货(e.g)]) if (!this.放过.has(q) && this.在卡(q)) { this.放过.add(q); for (const [取, 放] of this.条(q)) { const a = 取(); if (a.length) 放(a.constructor === Uint8Array ? 空8 : new a.constructor(0)); } } return; } if (!this.好) { if (!this.开) return; yield this.开; if (!this.好) return; } const L = []; for (const q of this.货(e.g)) if (!this.归.has(q) && !this.占着.has(q) && this.在卡(q) && this.全在(q)) L.push(q); if (!L.length) return; for (const q of L) this.占着.add(q); /* 墙和家具合用一张光影图：谁先存归谁，另一包不再存，免得存进一份空的 */ this.写着++; try {
    const 份 = { 址: new URL(`冷/${++this.n}`, location.href).href, 项: [], 在: true, 读: null, 主: L, 用: 0 }, bs = []; let 起 = 0, 小 = [], sn = 0;
    const 抓 = L.flatMap((q) => this.条(q).map(([取, 放]) => [q, 取(), 放])), 合 = new Map(); /* 要分许多帧存：一开头先全抓在手里，中途谁倒空了也不怕 */ for (const [q, a, 放] of 抓) { const 老 = 合.get(a); if (老 !== undefined) { 份.项.push({ q, 放, 型: a.constructor, 起: 老, 数: a.length }); continue; } /* 几块合用一份的，只存一回 */ 合.set(a, 起); const l = a.byteLength; 份.项.push({ q, 放, 型: a.constructor, 起, 数: a.length }); 小.push(a); const 补 = (8 - (l & 7)) & 7; if (补) 小.push(new Uint8Array(补)); 起 += l + 补; if ((sn += l) > 2 << 20) { bs.push(new Blob(小)); 小 = []; sn = 0; yield; } } if (小.length) bs.push(new Blob(小));
    let ok = false; yield Promise.race([this.柜.put(份.址, new Response(new Blob(bs))), 睡(20000).then(() => { throw new Error('盘 20 秒没存完'); })]).then(() => { ok = true; }, (x) => { console.warn('存不下了，后面的照旧留在内存里', x?.name || x); this.好 = false; }); for (const q of L) this.占着.delete(q); if (!ok) return;
    this.账.存++; this.账.存字 += 起; this.去(份, (q) => this.留.has(q)); /* 存到一半，家具来了，说这张要留着 */ for (const q of 份.主) this.归.set(q, 份); this.倒(份); } finally { this.写着--; for (const q of L) this.占着.delete(q); }
  }
  /** 网页里那份还齐不齐 */
  全在(q) { return this.条(q).every(([取]) => 取().length > 0); }
  /** 显卡那份放掉以后还补不补得回来：网页里有，或者盘里有。补不回来的不许放；还糊着的也不放，等它换清楚 */
  能放(q) { if (q.isTexture) { if (q.userData.糊 || q.userData.换) return false; if (!放内存 || !q.isCompressedTexture) return true; } else if (!放内存 || !q.userData.可放) return true; return this.归.has(q) || this.全在(q); }
  空(份) { if (!份.在) return; for (const q of 份.项) q.放(q.型 === Uint8Array ? 空8 : new q.型(0)); 份.在 = false; for (const q of 份.主) if (q.isTexture) q.onUpdate = this.看传; }
  /** 都在显卡上了才倒空；还有没传的就先留着 */
  倒(份) { if (!份.用 && 份.主.every((q) => this.在卡(q))) this.空(份); }
  去(份, 要去) { const n = 份.主.length; 份.主 = 份.主.filter((q) => !要去(q)); if (份.主.length < n) 份.项 = 份.项.filter((p) => !要去(p.q)); }
  /** 兜底：万一还有谁没打招呼就用了倒空的图，传上去的是空的。马上从盘里取回来再传一次 */
  看传 = (t) => { const f = this.归.get(t); if (this.全在(t) || t.补着) return; this.账.空传++; if (!f) return; t.补着 = true; f.用++; this.读(f).then(() => { t.needsUpdate = true; }, (x) => { console.warn('补传没成，按网址重下', x); return this.救回(t); }).then(() => 睡(1500)).then(() => { t.补着 = false; f.用--; this.倒(f); }); };
  /** 抱枕、门、能变的家具是单独的件，会被人拿到别处去用。它们用的图一直留在网页里；早收进盘里的，先取回来 */
  *赎(g) {
    const T = new Set(), S = new Map(); g.traverse((o) => { if (o.geometry && !o.geometry.userData.可放) for (const m of 料们(o)) 图们(m, this.摞, T); });
    for (const t of T) { if (!t.isCompressedTexture) continue; this.留.add(t); const f = this.归.get(t); if (f) (S.get(f) || S.set(f, new Set()).get(f)).add(t); }
    for (const [f, L] of S) { f.用++; try { if (!f.在) yield this.读(f).catch(() => {}); if (f.在) { this.去(f, (q) => L.has(q)); for (const t of L) { this.归.delete(t); t.onUpdate = null; this.账.赎++; } } else for (const t of L) { this.去(f, (q) => q === t); this.归.delete(t); t.onUpdate = null; if (!this.全在(t)) this.救回(t); /* 读不回来：显卡上那份先别放（能放 会说不许），按网址重下 */ } } finally { f.用--; this.倒(f); } }
  }
  /** 备画法、传显卡。要用的图和形有收进盘里的，先取回来再传，传完再倒空。墙放掉以后家具才下完，合用的光影图就要这样。全：少一样就算没成 */
  *热(g, 兆, { 全 = false, 外 = false, 止 = null } = {}) {
    if (!放内存) { yield* 热身(this.w, g, this.摞, 兆); return; }
    if (!外) yield* this.赎(g); const 用 = new Set(), S = new Set(); g.traverse((o) => { if (o.geometry) 用.add(o.geometry); for (const m of 料们(o)) 图们(m, this.摞, 用); }); const 该在 = (q) => q.isCompressedTexture || q.userData?.可放;
    try { for (let 次 = 0; ; 次++) { if (止?.()) break;
      for (const q of 用) { const f = this.归.get(q); if (f && !this.在卡(q) && !S.has(f)) { S.add(f); f.用++; } } // 墙和家具合用一份时，都传完了才放
      if (S.size) yield Promise.all([...S].map((f) => (f.在 ? null : this.读(f).catch(() => {}))));
      for (const q of 用) if ((q.isCompressedTexture || q.userData?.可放) && !this.在卡(q) && !this.全在(q)) { if (q.isTexture) yield this.救回(q); if (全 && !this.全在(q)) throw new Error('没取出来'); } // 盘里那份没了：光影图按网址再下一回，别的整包重下
      yield* 热身(this.w, g, this.摞, 兆);
      if (止?.() || ![...用].some((q) => 该在(q) && !this.在卡(q) && !this.全在(q))) break; if (次 >= 3) { if (全) throw new Error('没取出来'); break; } // 等盘、等显卡的当口，有的被收走、倒空了：热身 不传空的，这里取回来再传一遍。屋已经收起来了就不取，回来再说
    } } finally { for (const f of S) { f.用--; this.倒(f); } }
  }
  /** 从盘里取。最多等 8 秒：盘一直不回话，就当取不出来，走整包重下（光影图按网址重下） */
  读(份) { return (份.读 ||= Promise.race([(async () => { const r = await this.柜.match(份.址); if (!r) throw new Error('盘里那份没了'); return r.arrayBuffer(); })(), 睡(8000).then(() => { throw new Error('盘 8 秒没回话'); })]).then((b) => { for (const q of 份.项) q.放(new q.型(b, q.起, q.数)); 份.在 = true; this.账.取++; }).finally(() => { 份.读 = null; })); }
  /** 盘里那份读不回来的光影图：按网址重下，没成就隔几秒再试，直到成。不是光影图的回 false */
  async 救回(t) {
    if (this.救着.has(t)) return this.救着.get(t); const p = (async () => { for (let n = 0; !this.w.disposed; n++) { let ok = false; try { ok = await this.w.救(t); } catch { /* 下一回再试 */ } if (ok === null) return false; if (ok) { this.账.救++; const f = this.归.get(t); if (f) this.去(f, (x) => x === t); this.归.delete(t); t.onUpdate = null; return true; } await 睡(Math.min(3000 * 1.6 ** n, 20000)); } return false; })().finally(() => this.救着.delete(t)); this.救着.set(t, p); return p;
  }
  /** 走远了、显卡那份也放掉了：这一间从「到了的」名单上拿下来，等走回来再取。没存好的先不动 */
  冻(id) {
    const e = this.册.get(id), pk = this.w.pk; if (!e || e.冻 || e.化) return false; let 有 = false; for (const q of this.货(e.g)) { const f = this.归.get(q); if (f) 有 = true; if (f?.在 && !f.用) this.空(f); } if (!有) return false;
    e.冻 = true; e.g.visible = false; delete pk.groups[id]; const p = pk.byId[id]; if (p) p.failAt = Infinity; /* 别家看见「刚没下成」就先不去重下，等我取 */ this.账.冻++; return true;
  }
  有(id) { return !!this.册.get(id)?.冻; }
  /** 走回来了：从盘里取，传给显卡，再放回名单。取不出来就整包重下 */
  化(id, 急 = 0) {
    const e = this.册.get(id); if (!e) return Promise.resolve(null); if (e.化) { e.急 = Math.min(e.急, 急); return e.化; } if (!e.冻) return Promise.resolve(e.g); const w = this.w, pk = w.pk, t0 = now(); e.急 = 急;
    return (e.化 = w.活.加(`取${id}`, this.热(e.g, 3, { 全: true }), () => e.急)
      .then(() => { this.账.久 = Math.max(this.账.久 || 0, Math.round(now() - t0)); e.化 = null; e.冻 = false; delete pk.byId[id].failAt; pk.groups[id] = e.g; w.空?.delete(e.g); w.藏?.set(e.g, now()); w.重看(); w.补钩(id, e.g); return e.g; }, (x) => { console.warn('盘里那份取不出来，重下', id, x); this.账.坏++; e.化 = null; this.册.delete(id); delete pk.byId[id].failAt; e.g.removeFromParent(); w.movers = (w.movers || []).filter((m) => m.pkg !== e.g); w.mixers = (w.mixers || []).filter((m) => m.root !== e.g); return w.下(id); }));
  }
  在卡(q) { return 在卡(this.w.renderer, q); }
  /** 还有没有能存的（先糊后清的图换清楚以后，要补存一回） */
  欠(id) { const e = this.册.get(id); if (!e || e.冻 || !(this.好 || e.不存)) return false; for (const q of this.货(e.g)) if (!this.归.has(q) && !this.放过.has(q) && this.在卡(q) && this.全在(q)) return true; return false; }
  dispose() { this.还?.(); if (this.柜) caches.delete(this.名).catch(() => {}); this.好 = false; }
}

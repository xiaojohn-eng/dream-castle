// 并件（标准、精细、手机、游戏四档都用）和游戏档：跑着玩用的一套省法。一个参数就切——网址加 ?q=game，或 viewer.setQuality('game')；手机自动换成手机那套数。
// 游戏里一行：import { 画质档 } from '../viewer/game.js'; 画质档(viewer, '游戏')；也可以 viewer.画质档('游戏')。
// 省在四处：不动的件按材质并成一件画；隔着墙看不见的房间不画；影子整座庄园只画一次，跑动时不重画；像素比、草叶、夜灯减量、环境遮蔽关掉。
// 光影图、天空、贴图、水面、树一样不少。每个数单独能改：viewer.game.o.xxx。
import * as THREE from 'three';

export const GAME = {
  high: { shadow: 2048, lamps: 4, blades: 1, room: 1e9, tiny: 0, merge: true, still: false },
  medium: { shadow: 2048, lamps: 4, blades: 1, room: 1e9, tiny: 0, merge: true, still: false },
  mobile: { pr: 1.25, shadow: 2048, lamps: 3, blades: 0, room: 1e9, tiny: 0.006, walk: true, 表: true, merge: true, still: false }, // 「表」先关着：查出旧表漏掉透明和镂空的，等新表逐点对过再开。开了以后走路时照「站在哪看得见哪几包」的表藏（src/game/看得见.js，和游戏页同一份）；不按米切：会把拱洞后面的房间切没（看图查出）
  game: { pr: 1.25, shadow: 4096, lamps: 2, blades: 0.5, room: 12, tiny: 0.006, merge: true, still: true },
  gamem: { pr: 1, shadow: 2048, lamps: 0, blades: 0, room: 8, tiny: 0.010, merge: true, still: true },
};
const NAMES = { 游戏: 'game', 精细: 'high', 标准: 'medium', 手机: 'mobile', 省电: 'low', 自动: 'auto' };
/** 换画质档。改 = 只想动其中几个数，如 画质档(viewer, '游戏', { pr: 1, blades: 0 }) */
export function 画质档(v, 名 = '游戏', 改) {
  if (v.外景) return v.外景.改({ ...(改 || {}) }); // 游戏自己的 World：档位由它的 tier 定，这里只改外景那几个数（见 for-game.js）
  v.setQuality(NAMES[名] || 名); if (改 && v.game) { v.game.use({ ...v.game.o, ...改 }); if (改.pr) { v.renderer.setPixelRatio(Math.min(devicePixelRatio, 改.pr)); v.resize(); } if (改.shadow) v.look.shadowSize(改.shadow); if (改.lamps !== undefined) (v.lampPool || []).forEach((l, i) => { l.visible = i < 改.lamps; }); }
  return v.tier;
}
const INDOOR = /^(shell|furn)_/;
const same = (a, b) => { for (let i = 0; i < 16; i++) if (Math.abs(a[i] - b[i]) > 2e-4) return false; return true; };
const shown = (o, top) => { for (let q = o; q && q !== top; q = q.parent) if (!q.visible) return false; return true; };

export class Game {
  constructor(v, o) { this.v = v; this.o = { ...o }; this.packs = new Map(); this.t = 0; this.at = 0; this.roomT = 1; this.rooms = {}; }

  use(o) { this.o = { ...o }; this.roomT = 1; if (!o.tiny) this.unmask(); if (o.still && this.hot) this.hot = null; }

  /** 能并的件：不会动、一种材质、不是成片摆的、不是水 */
  list(g) { const L = []; g.traverse((o) => { if (o.isMesh && !o.isInstancedMesh && !o.isSkinnedMesh && !Array.isArray(o.material) && !o.userData.merged && o.geometry?.attributes?.position && !Object.keys(o.geometry.morphAttributes).length && o.material.userData?.look !== 'water' && shown(o, g)) L.push(o); }); return L; }

  update(dt) {
    this.t += dt; const G = this.v.pk?.groups; if (!G) return;
    if (this.o.merge) for (const [id, g] of Object.entries(G)) {
      if (id.startsWith('col_')) continue;
      let p = this.packs.get(id); if (!p) this.packs.set(id, (p = { id, g, at: this.t + 1.2, items: [], merged: [] }));
      if (p.done || this.busy || this.t < p.at) continue;
      if (id === 'first' && !['facade', 'out_s', 'out_w', 'out_n', 'out_nw'].every((k) => G[k])) continue; // 首屏简化件还要被整批换下，先不并
      if (!p.was) { p.was = new Map(); g.updateMatrixWorld(); g.traverse((o) => { if (o.isMesh) p.was.set(o, o.matrixWorld.elements.slice()); }); p.at = this.t + 0.7; continue; } // 隔一会儿再看一眼，动了的就是会动的件
      this.busy = this.merge(p).catch((e) => console.warn('并件没成，照原样画', id, e)).then(() => { this.busy = null; if (this.packs.get(p.id) === p) this.freeze(p); p.done = true; p.was = null; });
    }
    if (!this.hot && !this.busy && this.packs.size > 5 && [...this.packs.values()].every((p) => p.done)) this.hot = this.warm();
    this.watch(); if ((this.fullT = (this.fullT || 0) + dt) > 0.25) { this.fullT = 0; const L = [...this.packs.values()].filter((p) => p.done); const p = L[(this.fi = ((this.fi || 0) + 1) % (L.length || 1))]; if (p && p.g.visible) THREE.Object3D.prototype.updateMatrixWorld.call(p.g); } // 兜底：轮着把每个包从头算一遍位置
    if ((this.roomT += dt) > 0.2) { this.roomT = 0; this.showRooms(); }
    this.照表();
  }

  async merge(p) {
    const by = new Map(); let t0 = performance.now(); const rest = async () => { if (performance.now() - t0 > 6) { await new Promise((r) => setTimeout(r, 4)); t0 = performance.now(); } };
    for (const o of this.list(p.g)) {
      const w = p.was.get(o); if (!w || !same(w, o.matrixWorld.elements)) continue;
      const a = o.geometry.attributes, k = [o.material.uuid, a.normal ? 1 : 0, a.uv ? 1 : 0, a.uv1 ? 1 : 0, a.color ? a.color.itemSize : 0, +o.castShadow, +o.receiveShadow, o.renderOrder].join('|'); (by.get(k) || by.set(k, []).get(k)).push(o);
    }
    const inv = p.g.matrixWorld.clone().invert(), v3 = new THREE.Vector3(), nm = new THREE.Matrix3();
    for (const L of by.values()) {
      if (L.length < 2 || !this.v.game) continue;
      let nv = 0, ni = 0; for (const o of L) { nv += o.geometry.attributes.position.count; ni += (o.geometry.index || o.geometry.attributes.position).count; }
      const A0 = L[0].geometry.attributes, P = new Float32Array(nv * 3), N = A0.normal && new Int16Array(nv * 4), U = A0.uv && new Float32Array(nv * 2), U1 = A0.uv1 && new Float32Array(nv * 2), C = A0.color && new Float32Array(nv * A0.color.itemSize), I = new Uint32Array(ni); let v = 0, i = 0; const parts = [];
      for (const o of L) {
        const a = o.geometry.attributes, ix = o.geometry.index, n = a.position.count, M = o.matrixWorld, flip = M.determinant() < 0, s = i; nm.getNormalMatrix(M);
        for (let k = 0; k < n; k++) {
          v3.fromBufferAttribute(a.position, k).applyMatrix4(M); P[(v + k) * 3] = v3.x; P[(v + k) * 3 + 1] = v3.y; P[(v + k) * 3 + 2] = v3.z;
          if (N) { v3.fromBufferAttribute(a.normal, k).applyMatrix3(nm).normalize(); N[(v + k) * 4] = v3.x * 32767; N[(v + k) * 4 + 1] = v3.y * 32767; N[(v + k) * 4 + 2] = v3.z * 32767; }
          if (U) { U[(v + k) * 2] = a.uv.getX(k); U[(v + k) * 2 + 1] = a.uv.getY(k); }
          if (U1) { U1[(v + k) * 2] = a.uv1.getX(k); U1[(v + k) * 2 + 1] = a.uv1.getY(k); }
          if (C) for (let c = 0, q = a.color.itemSize; c < q; c++) C[(v + k) * q + c] = a.color.getComponent(k, c);
        }
        const m = ix ? ix.count : n; for (let k = 0; k < m; k += 3) { const x = ix ? ix.getX(k) : k, y = ix ? ix.getX(k + 1) : k + 1, z = ix ? ix.getX(k + 2) : k + 2; I[i++] = v + x; I[i++] = v + (flip ? z : y); I[i++] = v + (flip ? y : z); }
        v += n; parts.push({ o, m: M.elements.slice(), mat: o.material, a: s, b: i }); await rest();
      }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); if (N) g.setAttribute('normal', new THREE.BufferAttribute(N, 4, true)); if (U) g.setAttribute('uv', new THREE.BufferAttribute(U, 2)); if (U1) g.setAttribute('uv1', new THREE.BufferAttribute(U1, 2)); if (C) g.setAttribute('color', new THREE.BufferAttribute(C, A0.color.itemSize)); g.setIndex(new THREE.BufferAttribute(I, 1)); g.computeBoundingSphere();
      const q = new THREE.Mesh(g, L[0].material); q.name = `并_${L[0].material.name}`; q.userData.merged = true; q.castShadow = L[0].castShadow; q.receiveShadow = L[0].receiveShadow; q.renderOrder = L[0].renderOrder; q.matrixAutoUpdate = false; q.matrix.copy(inv); q.raycast = () => {}; // 点东西还是点原件
      p.g.add(q); q.updateMatrixWorld(true); p.merged.push(q); for (const e of parts) { e.q = q; e.o.visible = false; e.o.userData.inOne = true; e.o.geometry.dispose(); p.items.push(e); } await rest();
    }
  }
  /** 提前把材质都编好、贴图都传给显卡，跑到新地方才不会顿一下 */
  async warm() {
    const v = this.v, R = v.renderer, seen = new Set(), wait = () => new Promise((r) => setTimeout(r, 12)); this.ready = false;
    try {
      const nr = v.look.near; if (nr && this.o.blades > 0 && !nr.mesh) nr.build();
      if (R.compileAsync) await R.compileAsync(v.scene, v.camera);
      const T = []; if (this.o.still) v.scene.traverse((o) => { if (o.isMesh) for (const m of [].concat(o.material)) if (!seen.has(m)) { seen.add(m); for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'lightMap', 'emissiveMap', 'alphaMap']) if (m[k] && !seen.has(m[k])) { seen.add(m[k]); T.push(m[k]); } } });
      for (let i = 0; i < T.length && v.game === this; i++) { R.initTexture(T[i]); if (i % 4 === 3) await wait(); }
    } catch (e) { console.warn('提前编材质没成，不影响用', e); }
    this.ready = true;
  }
  /** 太小太远的件（占不到十来个像素）先不画 */
  tiny(e) {
    const o = e.o, g = o.geometry; if (!e.c) { if (o.isInstancedMesh) { o.boundingSphere || o.computeBoundingSphere(); } else g.boundingSphere || g.computeBoundingSphere(); const s = o.isInstancedMesh ? o.boundingSphere : g.boundingSphere, m = o.matrixWorld.elements; e.r = s.radius * Math.hypot(m[0], m[1], m[2]); e.c = s.center.clone(); }
    const d = (this._p ||= new THREE.Vector3()).copy(e.c).applyMatrix4(o.matrixWorld).distanceTo(this.v.camera.position), on = e.r > d * this.o.tiny * (o.layers.mask ? 0.88 : 1); o.layers.mask = on ? 1 : 0;
  }
  unmask() { this.亮 = 2; this.照表(); for (const p of this.packs.values()) for (const e of p.items) if (e.solo || e.out) e.o.layers.mask = 1; }
  /** 不动的件不再每帧算位置，只算会动的；一种材质又给成片的、又给单件用的，各拿一份，免得每帧来回认 */
  freeze(p) {
    const g = p.g; p.move = new Set(); p.roots = new Set(); const inOne = new Set(p.items.map((e) => e.o)), sig = new Map(); p.swap = [];
    g.traverse((o) => {
      if (!o.isMesh || o.userData.merged) return;
      if (o.isSkinnedMesh) { let q = o; while (q.parent && q.parent !== g) q = q.parent; p.roots.add(q); }
      else if (!inOne.has(o)) { const w = p.was.get(o); if (!w || !same(w, o.matrixWorld.elements)) { p.move.add(o); p.items.push({ o, m: null, mat: o.material, solo: true, out: true }); } else if (shown(o, g)) p.items.push({ o, m: o.matrixWorld.elements.slice(), mat: o.material, solo: true }); }
    });
    g.traverse((o) => {
      if (!o.isMesh || Array.isArray(o.material) || !shown(o, g)) return; const a = o.geometry.attributes, k = [+!!o.isInstancedMesh, +!!o.instanceColor, +!!o.isSkinnedMesh, +(a.color?.itemSize === 4), +!!a.tangent, Object.keys(o.geometry.morphAttributes).length].join(''), m = o.material;
      const s = sig.get(m) || sig.set(m, { k, by: {} }).get(m); if (s.k === k) return;
      const c = (s.by[k] ||= (() => { const c = m.clone(); c.onBeforeCompile = m.onBeforeCompile; c.customProgramCacheKey = m.customProgramCacheKey; c.clippingPlanes = m.clippingPlanes; if (this.v.clipMats.has(m)) this.v.clipMats.add(c); const q = this.v.look.mats.get(m); if (q) this.v.look.mats.set(c, q); return c; })()); o.material = c; p.swap.push([o, m, c]);
      const e = p.items.find((e) => e.o === o); if (e) e.mat = c;
    });
    g.updateMatrixWorld = () => { for (const o of p.move) o.updateWorldMatrix(true, false); for (const r of p.roots) r.updateMatrixWorld(); }; this.flat = null;
  }
  /** 一帧看一小批：有件动了（门开了、换了材质），就把它从并件里拿出来，照原件画 */
  watch() {
    const all = (this.flat && this.n === this.count()) ? this.flat : (this.n = this.count(), this.flat = [...this.packs.values()].flatMap((p) => p.items.map((e) => (e.p = p, e))));
    for (let k = 0; k < Math.min(240, all.length); k++) {
      const e = all[(this.at = (this.at + 1) % all.length)]; if (!e.p.g.visible) continue; if (this.o.tiny && (e.solo || e.out)) this.tiny(e); if (e.out) continue; e.o.updateWorldMatrix(true, false);
      if (e.o.material !== e.mat) { this.split(e.p); return; } // 光影图刚贴上，这个包整个重并
      if (this.moved(e)) { for (const x of e.p.items) if (!x.out && x !== e) { x.o.updateWorldMatrix(true, false); this.moved(x); } return; } // 一件动了，同一包的马上全看一遍（一扇门好几块一起动）
    }
  }
  moved(e) {
    if (same(e.m, e.o.matrixWorld.elements) && shown(e.o.parent, e.p.g)) return false; e.out = true; e.p.move?.add(e.o); if (e.solo) return true;
    const ix = e.q.geometry.index; ix.array.fill(0, e.a, e.b); ix.addUpdateRange(e.a, e.b - e.a); ix.needsUpdate = true; e.o.visible = true; delete e.o.userData.inOne; return true;
  }
  count() { let n = 0; for (const p of this.packs.values()) n += p.items.length; return n; }
  split(p) { for (const e of p.items) e.o.layers.mask = 1; delete p.g.updateMatrixWorld; for (const [o, m, c] of p.swap || []) { if (o.material === c) o.material = m; this.v.look.mats.delete(c); c.dispose(); } for (const e of p.items) if (!e.solo) { e.o.visible = true; delete e.o.userData.inOne; } for (const q of p.merged) { q.removeFromParent(); q.geometry.dispose(); } this.packs.delete(p.id); this.flat = null; }

  /** 只画身边的房间；分层看、进房间看的时候照旧全画 */
  /** 手机走路：隔着墙、被城堡整个挡住的包不画。没有表的地方、和表对不上的包，都照画；拍影子那一帧（unmask）全放出来 */
  照表(关) {
    const v = this.v, G = v.pk?.groups; if (!G) return; const 藏 = (this.藏着 ||= new Set()), 用 = !关 && this.o.表 && v.mode === 'walk' && !v.roomView;
    if (用 && !this.眼 && !this.取表) this.取表 = import('../game/看得见-看房.js').then(({ 看得见 }) => { this.眼 = new 看得见((id) => { const p = v.pk.byId[id]; return p && v.pk.url(p); }); }, (e) => console.warn('可见表没下来，全画', e));
    let r = null; const c = v.camera.position, now = performance.now(); if (用 && this.眼 && !(this.亮 > 0)) { const q = (this.前 ||= { p: c.clone(), t: now, v: new THREE.Vector3() }), dt = (now - q.t) / 1000; if (dt > 0.05) { q.v.subVectors(c, q.p).divideScalar(dt); if (dt > 0.5 || q.v.length() > 12) q.v.set(0, 0, 0); q.p.copy(c); q.t = now; } r = this.眼.问([0, 0.25, 0.5].map((s) => [c.x + q.v.x * s, c.y + q.v.y * s, c.z + q.v.z * s])); if (r?.缺((id) => !!G[id])) r = null; } // 该挡光的墙还没下来就先全画。半秒后要去的地方也先画上
    if (this.亮 > 0) this.亮--; const n = Object.keys(G).length; if (r === this.这眼 && n === this.几包) return; this.这眼 = r; this.几包 = n;
    for (const [id, g] of Object.entries(G)) { if (!g || id.startsWith('col_')) continue; if (r && !r.包(id)) { if (g.visible) { g.visible = false; 藏.add(id); } } else if (藏.delete(id)) g.visible = true; }
  }
  showRooms(all) {
    if (this.o.表 && this.藏着?.size && this.这眼) return; // 藏着的归表管
    const v = this.v, c = v.camera.position, lv = c.y < 4.6 ? 0 : c.y < 10.1 ? 1 : 2; all ||= this.o.room > 1e6 || (this.o.walk && v.mode !== 'walk') || v.mode === 'level' || v.mode === 'coaster' || !!v.roomView;
    for (const [id, g] of Object.entries(v.pk.groups)) {
      if (!INDOOR.test(id)) continue; const key = id.replace(INDOOR, ''), r = (this.rooms[key] ||= (v.sceneDef.rooms || []).find((x) => x.id === key) || { none: 1 });
      if (all || !r.polygon) { g.visible = true; continue; }
      const L = { F1: 0, F2: 1 }[r.level] ?? 2; if (L === 2) { g.visible = id[0] === 's' || c.y > 7; continue; } // 屋顶的房子从外面就看得见，屋顶的家具在地上看不见
      let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; if (!r.box) { for (const [x, y] of r.polygon) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } r.box = [x0, x1, y0, y1]; }
      const b = r.box, d = Math.hypot(Math.max(b[0] - c.x, 0, c.x - b[1]), Math.max(b[2] + c.z, 0, -c.z - b[3])); g.visible = d < (L === lv ? this.o.room : this.o.room * 0.5) * (g.visible ? 1.15 : 1);
    }
  }
  off() { for (const p of [...this.packs.values()]) this.split(p); if (this.v.pk) { this.照表(true); this.showRooms(true); } this.feet?.removeFromParent(); this.feet?.geometry.dispose(); this.feet?.material.dispose(); this.feet = null; }

  /** 小人脚下的影子：一笔画完 n 个，不占实时阴影。set(第几个, x, y, z, 半径, 身高)，y 是脚底高度；半径给 0 就是没有 */
  blobs(n) {
    const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'), gr = x.createRadialGradient(32, 32, 4, 32, 32, 32); gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(0.55, 'rgba(0,0,0,.75)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = gr; x.fillRect(0, 0, 64, 64);
    const g = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), m = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), color: 0, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8, fog: false });
    const f = (this.feet = new THREE.InstancedMesh(g, m, n)); f.name = '小人影子'; f.frustumCulled = false; f.renderOrder = 2; const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), Z = new THREE.Vector3(), Y = new THREE.Vector3(0, 1, 0); for (let i = 0; i < n; i++) f.setMatrixAt(i, M.makeScale(0, 0, 0)); this.v.scene.add(f);
    f.set = (i, px, py, pz, r, h = 1) => { const D = this.v.look.U.uSunD.value, l = Math.hypot(D.x, D.z) || 1, out = this.v.look.U.uOutside.value > 0.5 ? Math.min(2.2, (h * l) / Math.max(0.15, D.y)) : 0; m.opacity = this.v.time === 'day' ? 0.5 : 0.35; Q.setFromAxisAngle(Y, Math.atan2(-D.x, -D.z)); P.set(px - (D.x / l) * out * 0.5, py + 0.02, pz - (D.z / l) * out * 0.5); f.setMatrixAt(i, M.compose(P, Q, Z.set(r * 2.1, 1, r * 2.1 + out))); f.instanceMatrix.needsUpdate = true; };
    return f;
  }
}

// 给游戏用的外景：真天空、三层山、围墙外一圈树林和田、真草坪、脚边的草叶、会反光的水、整座庄园的树影房影。
// 看房那边同一套东西（look.js / far.js / near.js），这里只是接到游戏的 World 上。挂法是游戏的一个 mod，两行：
//   import { 外景 } from '../viewer/for-game.js';     this.mods.push(外景(params));
// 开关：网址 ?env=0 全关，?grass=0…1 草叶多少，?time=day|dusk|night；跑起来以后 world.外景.改({ 草: 0.3, 影: 1, 树: 1 })，或 画质档(world, '游戏', { 草: 0.3 })。
import * as THREE from 'three';
import { Look, kindOf } from './look.js';
import { NearGrass } from './near.js';

// 草 = 草叶多少（1 = 两万一千丛）；影图 = 整座庄园影子那张图多大；小图 = 用手机那套天空、草、树图
export const 外景档 = { low: { 草: 0.2, 影图: 2048, 小图: true }, mid: { 草: 0.6, 影图: 3072, 小图: false }, high: { 草: 1, 影图: 4096, 小图: false } };
const INDOOR = /^(shell|furn)_/, WATER = /^(水_|FTN_水_|FTN_清水)/, DYN = /柱|花|膜|帘/;
const EST = /* glsl */`uniform highp sampler2D uEst; uniform mat4 uEstM; uniform float uEstN;
float estate(vec3 w, vec3 n) { // 整座庄园的影子：只画过一次的一张深度图，四点一混
  if (uEstN < 1.0) return 1.0; vec3 p = (uEstM * vec4(w + n * 0.10 + uSunD * 0.14, 1.0)).xyz; if (min(p.x, p.y) < 0.002 || max(p.x, p.y) > 0.998) return 1.0;
  vec2 t = p.xy * uEstN - 0.5, i = floor(t), f = t - i; ivec2 q = ivec2(i);
  vec4 s = step(vec4(p.z), vec4(texelFetch(uEst, q, 0).r, texelFetch(uEst, q + ivec2(1, 0), 0).r, texelFetch(uEst, q + ivec2(0, 1), 0).r, texelFetch(uEst, q + ivec2(1, 1), 0).r));
  return mix(mix(s.x, s.y, f.x), mix(s.z, s.w, f.x), f.y);
}`;

class GameLook extends Look {
  /** 游戏自己给材质穿的着色（颜色还原、挡住就半透）先做，再做这边的 */
  take(m, kind, was, bake, pkg) {
    const own = Object.hasOwn(m, 'onBeforeCompile') ? m.onBeforeCompile : null, k0 = Object.hasOwn(m, 'customProgramCacheKey') ? m.customProgramCacheKey : null;
    super.take(m, kind, was, bake, pkg); const mine = m.onBeforeCompile, k1 = m.customProgramCacheKey, sun = !m.isMeshBasicMaterial && kind !== 'water' && kind !== 'glass';
    m.onBeforeCompile = (s, r) => {
      own?.call(m, s, r); mine.call(m, s, r); if (!sun) return; Object.assign(s.uniforms, this.E);
      s.fragmentShader = s.fragmentShader.replace('void main() {', `${EST}\nvoid main() {`).replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n { float es = estate(vFogWorld, inverseTransformDirection(normal, viewMatrix)); reflectedLight.directDiffuse *= es; reflectedLight.directSpecular *= es; }');
    };
    m.customProgramCacheKey = () => `外景${own ? 1 : 0}${m.vertexColors ? 'c' : ''}|${k0 ? k0.call(m) : ''}|${k1.call(m)}`;
  }
}

class Outside {
  constructor(params) { this.p = params; this.on = params.env !== '0'; }
  async init(game) {
    const w = (this.w = game.world); if (!this.on || !w) return; w.外景 = this; this.o = { ...(外景档[w.tierName] || 外景档.mid) }; if (this.p.grass !== undefined && Number.isFinite(+this.p.grass)) this.o.草 = Math.max(0, Math.min(1, +this.p.grass));
    const v = (this.v = { tier: this.o.小图 ? 'mobile' : 'medium', scene: w.scene, renderer: w.renderer, camera: w.camera, root: w.root, pk: w.pk, sky: w.sky, mode: 'walk', time: 'day', roomEnv: null, timesTable: { day: { env: 0 }, dusk: { env: 0 }, night: { env: 0 } }, sun: { color: new THREE.Color(), intensity: 0 }, game: { o: { still: true, blades: this.o.草 }, unmask() {} }, get disposed() { return w.disposed; } });
    const L = (this.look = new GameLook(v)); L.E = { uEst: { value: null }, uEstM: { value: new THREE.Matrix4() }, uEstN: { value: 0 } }; for (const t of ['day', 'dusk', 'night']) L.envs[t] = new THREE.Texture(); // 游戏里的材质不用环境反光，那一份不算
    L.on = true; L.U.uLook.value = 1; L.U.uGlassK.value = 0.93; L.near = new NearGrass(L);
    const 草 = import('../game/数据/草坪图.json').then((k) => this.铺草(k.default)).catch((e) => console.warn('草坪图没取到，照旧自己照', e)); // 每块草坪的割草方向和深浅，早就照好存着的：不跟着哪包先到变，也省得再照
    this.was = { hemi: w.hemi.intensity, far: w.camera.far };
    this.yard = new THREE.Group(); this.yard.name = '园里的树'; w.scene.add(this.yard); this.ghosts = []; this.waters = [];
    for (const [id, g] of Object.entries(w.pk.groups)) this.dress(id, g);
    const load = w.onPackageLoaded; w.onPackageLoaded = (id, p, g) => { try { this.oldTrees(id, g); } catch (e) { console.warn('旧树没换成', id, e); } load.call(w, id, p, g); };
    w.hooks.push((id, p, g) => this.dress(id, g));
    await Promise.race([Promise.all([L.start('day'), Promise.race([草, new Promise((r) => setTimeout(r, 3000))])]).then(() => this.时段(this.p.time)), new Promise((r) => setTimeout(r, 6000))]); // 图太慢就先用原来的天空，到了自己换上；草坪图最多等 3 秒
  }
  /** 存着的草坪图摊开：一段一段的（哪种色、连着几格） */
  铺草(T) {
    const { n, 色, 段 } = T[this.o.小图 ? '手' : '电'], s = atob(段), b = new Uint8Array(s.length); for (let i = 0; i < b.length; i++) b[i] = s.charCodeAt(i); const d = new Uint16Array(b.buffer), out = new Uint8Array(n * n * 4), u = new Uint32Array(out.buffer), c = 色.map((q) => new Uint32Array(new Uint8Array(q).buffer)[0]); let p = 0; for (let i = 0; i < d.length; i += 2) { u.fill(c[d[i]], p, p + d[i + 1]); p += d[i + 1]; } if (p !== n * n) throw new Error('草坪图不全');
    const L = this.look, t = new THREE.DataTexture(out, n, n, THREE.RGBAFormat); t.needsUpdate = true; L.U.uLawn.value.dispose(); L.U.uLawn.value = t; L.lawnAt = 0; this.草好 = true;
  }
  dress(id, g) {
    const L = this.look, inside = INDOOR.test(id);
    g.traverse((o) => { if (!o.isMesh || !o.material) return; for (const m of [].concat(o.material)) if (!L.mats.has(m)) {
      const water = WATER.test(m.name) && !DYN.test(m.name); if (inside && !water) continue; const plain = m.vertexColors && !m.map; if (plain) m.name = '合并纯色'; // 好多种材质并成的一种，名字只是头一个的，不能按名字认
      L.take(m, water ? 'water' : plain ? 'out' : kindOf(m, id), null, null, id); }
      if ([].concat(o.material).some((m) => m.userData.look === 'water')) { o.renderOrder = 1; o.castShadow = false; if (!inside) this.waters.push(o); } });
    if (inside) return; if (id === 'out_far') { g.visible = false; this.old = g; }
    const t = performance.now(); L.near.dirty = true; if (!this.草好) L.lawnAt = t + 1500; this.shotAt = t + 700;
  }
  /** 园子里还没换新模型的旧方块树：趁还没合并，记下每棵在哪、多高，换成和外圈一样的树；原件只拿来照影子 */
  oldTrees(id, g) {
    const F = this.look.far; if (INDOOR.test(id) || id === 'first' || !F) return; const M = new THREE.Matrix4(), b = new THREE.Box3(), h = (a, c) => { const s = Math.sin(a * 127.1 + c * 311.7) * 43758.5453; return s - Math.floor(s); };
    g.traverse((o) => {
      const m = o.material, G = o.geometry; if (!o.isInstancedMesh || !o.visible || Array.isArray(m) || !/树冠叶面|白桦叶面|果树叶面/.test(m.name) || m.alphaTest > 0 || m.transparent || (G.index || G.attributes.position).count > 270) return;
      G.boundingBox || G.computeBoundingBox(); o.updateWorldMatrix(true, false); const P = [], Q = [];
      for (let i = 0; i < o.instanceMatrix.count; i++) { o.getMatrixAt(i, M); b.copy(G.boundingBox).applyMatrix4(M.premultiply(o.matrixWorld)); const x = (b.min.x + b.max.x) / 2, z = (b.min.z + b.max.z) / 2; P.push(x, 0, z, b.max.y * 0.54); Q.push(/树冠/.test(m.name) ? i % 2 : 2, h(x, 3) > 0.5 ? 1 : 0, 0.55 + 0.38 * h(z, x), 0.6 + 0.4 * h(x, z)); }
      this.yard.add(F.cards(P, Q, { ...F.U, uNearCut: { value: 5.5 }, uGarden: { value: 1 } })); // 镜头钻到树底下时树冠让开，不糊一屏
      o.visible = false; this.ghosts.push(o); // 树干留着：走近了还看得见、撞得着
    });
  }
  /** 换时段。太阳、天光跟着天空图走 */
  async 时段(t = 'day') {
    const L = this.look, w = this.w, s = w.scene; if (!['day', 'dusk', 'night'].includes(t)) t = 'day'; const e = [s.environment, s.environmentIntensity]; await L.setTime(t); [s.environment, s.environmentIntensity] = e; if (w.disposed || !L.dome.visible) return;
    w.sun.color.copy(this.v.sun.color); w.sun.intensity = this.v.sun.intensity; w.hemi.intensity = { day: 1.15, dusk: 0.75, night: 0.4 }[t]; L.U.uHemiK.value = 1.0; const h = L.U.uHazeA.value; w.scene.fog.color.setRGB(h.x, h.y, h.z).multiplyScalar(0.8); w.scene.fog.near = 300; w.scene.fog.far = 4000; w.camera.far = 2600; w.camera.updateProjectionMatrix(); L.far.g.visible = true; this.shotAt = performance.now() + 100; this.ready = true;
  }
  改(o) { Object.assign(this.o, o); this.v.game.o.blades = this.o.草; if (o.影 !== undefined) { this.look.E.uEstN.value = 0; this.shotAt = o.影 ? 1 : 0; } if (o.影图) this.shotAt = 1; if (o.树 !== undefined && this.look.far) this.look.far.g.visible = !!o.树; return this.o; }
  /** 整座庄园的影子照一张：从太阳那边看过去的远近。会动的不照（它们有自己的影子） */
  shoot() {
    this.shotAt = 0; if (this.o.影 === 0) return; const w = this.w, L = this.look, r = w.renderer, n = this.o.影图, D = L.U.uSunD.value, G = w.pk.groups;
    if (this.rt?.width !== n) { this.rt?.dispose(); this.rt = new THREE.WebGLRenderTarget(n, n, { format: THREE.RedFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false, depthTexture: new THREE.DepthTexture(n, n, THREE.UnsignedShortType) }); }
    const c = (this.cam ||= new THREE.OrthographicCamera(-182, 182, 150, -150, 60, 560)); c.position.set(D.x * 300, D.y * 300, D.z * 300 - 14); c.lookAt(0, 0, -14); c.updateMatrixWorld();
    for (const o of this.ghosts) o.visible = true; const hide = [], swap = [], no = (o) => { if (o.visible) { o.visible = false; hide.push(o); } }; for (const o of w.scene.children) if (o !== w.root) no(o); for (const o of w.root.children) if (!Object.values(G).includes(o)) no(o); for (const m of w.movers || []) no(m.o);
    for (const [id, g] of Object.entries(G)) { if (INDOOR.test(id) || id === 'out_far') { no(g); continue; } g.traverse((o) => { if (!o.isMesh || !o.visible) return; const m = [].concat(o.material)[0], k = m.userData.look; if (k === 'water' || k === 'glass' || k === 'grass' || o.userData.ground || (m.transparent && !(m.alphaTest > 0))) { no(o); return; } swap.push([o, o.material]); o.material = this.depth(m); }); }
    const rt0 = r.getRenderTarget(), au = r.shadowMap.autoUpdate, nu = r.shadowMap.needsUpdate; r.shadowMap.autoUpdate = r.shadowMap.needsUpdate = false; r.setRenderTarget(this.rt); r.clear(); r.render(w.scene, c); r.setRenderTarget(rt0); r.shadowMap.autoUpdate = au; r.shadowMap.needsUpdate = nu;
    for (const [o, m] of swap) o.material = m; for (const o of hide) o.visible = true; for (const o of this.ghosts) o.visible = false;
    L.E.uEst.value = this.rt.depthTexture; L.E.uEstM.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(c.projectionMatrix).multiply(c.matrixWorldInverse); L.E.uEstN.value = n; this.shots = (this.shots || 0) + 1;
  }
  depth(m) { const k = m.alphaTest > 0 && m.map ? m.map.uuid : ''; return ((this.dm ||= {})[k] ||= new THREE.MeshDepthMaterial({ map: k ? m.map : null, alphaTest: k ? 0.4 : 0, side: THREE.DoubleSide, colorWrite: false })); }
  frame(dt) {
    if (!this.ready) return; const w = this.w, L = this.look, U = L.U, c = w.camera.position, D = U.uSunD.value, now = performance.now(); L.t += dt; U.uTime.value = L.t; L.dome.position.copy(c); U.uOutside.value = w.inside ? 0 : 1;
    w.sun.position.set(w.sun.target.position.x + D.x * 119, w.sun.target.position.y + D.y * 119, w.sun.target.position.z + D.z * 119);
    if (this.shotAt && now > this.shotAt) this.shoot();
    else if (!this.草好 && L.lawnAt && now > L.lawnAt) { L.lawnAt = 0; L.near.lawns(); } // 有存好的草坪图就不自己照：世界.js 每到一包院子都会来叫一回
    L.far.trees(); this.yard.visible = !!L.far.wood && this.o.树 !== 0; L.near.update(c);
    for (const o of this.waters) for (let q = o; q && q !== w.root && q.parent !== w.root; q = q.parent) q.visible = true; // 水面的原点在庄园正中，按原点算远近会把池子藏掉
  }
  dispose() { if (!this.look) return; this.look.dispose(); this.rt?.dispose(); for (const m of Object.values(this.dm || {})) m.dispose(); delete this.w.外景; }
}
/** 游戏里挂上就有外景。params 就是网址参数 */
export function 外景(params = {}) { return new Outside(params); }

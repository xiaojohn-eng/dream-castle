// 院子按 36 米一块切开，好让镜头外的不画。可同一种料切成好几块以后，一块一块地交给显卡，处理器要多跑好多趟。
// 这里把同一种料的几块放进同一份大的形里（每块还是自己那一段，远近、看不看得见照旧一块一块地判），排到一起时一次交过去。
// 画出来的一点不变：料、位置、三角、灯都一样，只是少叫几次显卡。
// 世界.js 用：new 连画(渲染器, 场景)；一包院子拼好、别家都认完以后  yield* 连形(g)。
import * as THREE from 'three';

let 共号 = 0;
/** 三维库按料的号排先后，号小的先画。以前一包拼完才拼下一包，号就跟着「哪包先到」走；现在几包交错着拼，号会乱，两样东西贴在一处时谁盖谁就变了。所以另记一个号，照它排 */
const 先后 = (m) => m.序 ?? m.id, 件先后 = (o) => o.序 ?? o.id;
/** 包下来的那一刻，料和件排到几号了 */
export const 记到 = () => [new THREE.Material().id, new THREE.Object3D().id];
/** 以前一到就当场拼完，拼出来的料、件紧跟着这一刻的号。现在晚几帧才拼出来，就给它记上那一刻的号，后头跟个小尾数；到之前就有的，号不动。
 *  几包合用的料，可能是后到的那包先做出来的。求：这一包头一回来要这份料，是在几号上，照那个编，就和一包一包拼时一样 */
export function 排号(g, [M, O], 求) { g.traverse((o) => { o.序 = o.id <= O ? o.id : O + (o.id - O) * 1e-7; for (const m of [].concat(o.material || [])) { const k = m.id <= M ? m.id : M + ((求?.get(m) ?? m.id) - M) * 1e-7; if (!(m.序 <= k)) m.序 = k; } }); }
const 样子 = (G) => Object.keys(G.attributes).sort().map((k) => { const a = G.attributes[k]; return `${k}${a.itemSize}${a.normalized ? 1 : 0}${a.array.constructor.name}`; }).join();
const 正 = (o) => { const e = o.matrix.elements; return e[0] === 1 && e[5] === 1 && e[10] === 1 && e[15] === 1 && !e[1] && !e[2] && !e[4] && !e[6] && !e[8] && !e[9] && !e[12] && !e[13] && !e[14]; };

/** 一包里同一种料的几块，形并到一份里。每块留着自己的一段、自己的包围盒；一份最多 65535 个点，编号还是两个字节 */
export function* 连形(g) {
  const F = new Map(); for (const o of g.children) {
    const G = o.geometry, m = o.material; if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh || Array.isArray(m) || m.transparent || o.children.length || o.castShadow || !G?.userData.可放 || G.userData.共 || !(G.index?.array instanceof Uint16Array) || G.drawRange.start || !正(o)) continue;
    const k = [m.uuid, o.receiveShadow, o.renderOrder, 样子(G)].join('|'); (F.get(k) || F.set(k, []).get(k)).push(o);
  }
  let 并 = 0; for (const L of F.values()) {
    let 批 = [], n = 0; const 批们 = []; for (const o of L) { const c = o.geometry.attributes.position.count; if (n + c > 65535) { 批们.push(批); 批 = []; n = 0; } 批.push(o); n += c; } 批们.push(批);
    for (const B of 批们) {
      if (B.length < 2) continue; let nv = 0, ni = 0; for (const o of B) { const G = o.geometry; G.boundingSphere || G.computeBoundingSphere(); G.boundingBox || G.computeBoundingBox(); nv += G.attributes.position.count; ni += G.index.count; } yield;
      const A = {}, 头 = B[0].geometry.attributes; for (const k of Object.keys(头)) { const a = 头[k], D = new a.array.constructor(nv * a.itemSize); let v = 0; for (const o of B) { const s = o.geometry.attributes[k].array; D.set(s, v); v += s.length; } A[k] = new THREE.BufferAttribute(D, a.itemSize, a.normalized); yield; }
      const I = new Uint16Array(ni); let v = 0, k = 0; const 段 = []; for (const o of B) { const G = o.geometry, s = G.index.array; 段.push([k, s.length]); for (let i = 0; i < s.length; i++) I[k++] = s[i] + v; v += G.attributes.position.count; } const X = new THREE.BufferAttribute(I, 1), 共 = { 号: ++共号, 块: B.length }; yield;
      B.forEach((o, i) => { const G = o.geometry; for (const q of Object.keys(A)) G.setAttribute(q, A[q]); G.setIndex(X); G.setDrawRange(...段[i]); G.userData.共 = 共; G.userData.段 = 段[i]; }); 并 += B.length - 1;
    }
  }
  return 并;
}

/** 排在一起、同一份形、同一种料的几块，攒着一次交给显卡 */
export class 连画 {
  constructor(r, scene) {
    // 先后在哪台机器上都要照这个排，所以放在「能不能成批交」前头
    r.setOpaqueSort((a, b) => a.groupOrder - b.groupOrder || a.renderOrder - b.renderOrder || 先后(a.material) - 先后(b.material) || a.materialVariant - b.materialVariant || a.z - b.z || 件先后(a.object) - 件先后(b.object)); // 和原来一字不差地排（同一份形的几块，件号本来就挨着）；影子料跟着它照着的那个料排，两样东西贴在一处时，谁盖谁不变
    r.setTransparentSort((a, b) => a.groupOrder - b.groupOrder || a.renderOrder - b.renderOrder || b.z - a.z || 件先后(a.object) - 件先后(b.object)); // 玻璃、纱：一样远的（合并过的原点都在正中，全一样远）原来就看件的号
    this.账 = { 省: 0 }; const gl = r.getContext(), 多 = gl.getExtension('WEBGL_multi_draw'); if (!多) return; const 头 = new Int32Array(256), 数 = new Int32Array(256), 画 = r.renderBufferDirect, 原 = gl.drawElements, me = this; let n = 0, q = null, 连 = false;
    gl.drawElements = function (mode, count, type, off) { if (连) 多.multiDrawElementsWEBGL(mode, 数, 0, type, 头, 0, n); else 原.call(gl, mode, count, type, off); };
    const 收 = () => { if (!q) return; const a = q; q = null; 连 = n > 1; if (连) me.账.省 += n - 1; try { 画.call(r, a[0], a[1], a[2], a[3], a[4], a[5]); } finally { 连 = false; n = 0; } };
    r.renderBufferDirect = function (cam, s, G, m, o, group) {
      const 共 = !me.关 && s === scene && !group && !m.wireframe && !r.getRenderTarget() ? G.userData.共 : null; /* 画进图里的（草坪图、整园影子）照旧一件一件交：最后一批等不到「画完」那一声 */ if (!共) { if (q) 收(); return 画.call(r, cam, s, G, m, o, group); }
      if (q && (q[2].userData.共 !== 共 || q[3] !== m || q[0] !== cam || q[4].receiveShadow !== o.receiveShadow || n === 256)) 收(); if (!q) { q = [cam, s, G, m, o, group]; n = 0; } 头[n] = G.drawRange.start * 2; 数[n++] = G.drawRange.count;
    };
    const 后 = scene.onAfterRender; scene.onAfterRender = function (...a) { 收(); return 后.apply(this, a); };
  }
}

/** 同一个料，又给成片摆的、又给单件、又给带骨头的用，三维库每帧来回重认画法。按用法各配一个影子料：别的全照着原来那个，改原来的，影子跟着变 */
const 头法 = new WeakMap(), 影子 = new WeakMap(); let 料号 = null;
const 影 = (m, more = {}) => { 料号 = new THREE.Material(); return Object.create(m, { id: { value: 料号.id, enumerable: true }, uuid: { value: 料号.uuid, enumerable: true }, 序: { get: () => 先后(m) }, ...more }); };
const 用法 = (o, m) => { const G = o.geometry, a = G.attributes, p = G.morphAttributes; return [o.isInstancedMesh ? 1 : 0, o.instanceColor ? 1 : 0, o.morphTexture ? 1 : 0, o.isSkinnedMesh ? 1 : 0, m.vertexColors && a.color?.itemSize === 4 ? 1 : 0, a.tangent && (m.normalMap || m.anisotropy > 0) ? 1 : 0, p.position?.length || 0, p.normal ? 1 : 0, p.color ? 1 : 0].join(''); };
export function 一料一法(g) {
  let n = 0; g.traverse((o) => { const m = o.material; if (!(o.isMesh || o.isPoints || o.isLine) || !m || Array.isArray(m) || !o.geometry?.attributes) return; const k = 用法(o, m), h = 头法.get(m); if (h === undefined) { 头法.set(m, k); return; } if (h === k) return; let S = 影子.get(m); if (!S) 影子.set(m, (S = new Map())); let q = S.get(k); if (!q) { S.set(k, (q = 影(m))); 头法.set(q, k); } o.material = q; n++; }); return n;
}

/** 透明又两面都画的（玻璃、纱、花瓣）：三维库每帧先画背面再画正面，两回中间把料改来改去，每回都要重认一遍画法。
 *  这里给它配两个影子料，一个只管背面、一个只管正面，别的全照着原来那个（改原来的，两个都跟着变）。画的次数、先后、颜色都一样。
 *  只管合起来的那些不动的件（可放）：会动的、抱得走的、车、瀑布，别家脚本要当一份料来换、来抄，不碰 */
const 两面 = new WeakMap();
export function 分两面(g) {
  let n = 0; const 走 = (o) => {
    for (const c of o.children) 走(c); const m = o.material, G = o.geometry; if (!o.isMesh || o.isSkinnedMesh || !G?.userData.可放 || Array.isArray(m) || !m || !m.transparent || m.side !== THREE.DoubleSide || m.forceSinglePass || G.groups.length) return;
    let P = 两面.get(m); if (!P) { const 配 = (side) => 影(m, { side: { value: side, writable: true, enumerable: true } }); 两面.set(m, (P = [配(THREE.BackSide), 配(THREE.FrontSide)])); }
    G.addGroup(0, Infinity, 0); G.addGroup(0, Infinity, 1); o.material = P; n++;
  }; 走(g); return n;
}

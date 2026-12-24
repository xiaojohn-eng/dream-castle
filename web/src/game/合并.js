// 一个包下来以后，把不会动的件合起来画：同一种材质画一次；没贴图的纯色材质先把颜色写进顶点，再全合成一种。
// 会动的（门、鱼、动物、过山车、水……）原样留着。合完换掉原来的件，光照图照样能贴（留第二套 UV 和 x_lm）。
import * as THREE from 'three';

const SPEC = /^(grass|leaf|leaf0|soil|soil0|brick|water|glass|blade)$/, GREEN = /紫杉|黄杨|花纹层|叶面|绿篱|灌木|leaves|leaf/i; // 画质那边有特别画法的，单独留着
const isPlain = (m) => !(m.userData.look && (SPEC.test(m.userData.look) || GREEN.test(m.name))) && !m.map && !m.normalMap && !m.roughnessMap && !m.metalnessMap && !m.emissiveMap && !m.alphaMap && !m.aoMap && !m.transparent && !(m.alphaTest > 0) && !(m.transmission > 0) && !(m.emissive && m.emissiveIntensity > 0 && m.emissive.r + m.emissive.g + m.emissive.b > 0.01);

/** 是不是金属：记在顶点颜色第四个数里（204，别的 255），合起来以后 屋里亮.js 靠它认。半透明、镂空的要用那个数，不记。买来的木柜、兰花、蛋糕数字也写 1，真的在金属贴图里，读不出，所以带贴图的只认名字里有金铜钢银的（合过的金属叫「合料_纯金」；「合料_纯」不认，那种合法里白的也写成了 1）。金砖、香槟金缎、盘金地毯只是名字里有金 */
const 是金 = (m) => m.metalness > 0.5 && !m.transparent && !(m.alphaTest > 0) && (!m.metalnessMap || /[金铜钢银]/.test(m.name)) && !/砖|缎|毯/.test(m.name);
/** 同一张底色图、不透明、不发光、没有特别画法的：手机上只认图和颜色，颜色写进顶点就能并成一件。外景按料名认草、土、叶、水、玻璃，这些不并 */
const 特别 = /草|lawn|leaf|leaves|叶|树|foliage|flowers|hydrangea|泥|土|soil|mulch|砖|玻璃|glass|水|water|pool|雾|涟漪|磨砂|防撞|背漆|格栅|紫杉|黄杨|花纹层|绿篱|灌木|纱|毛壳/i;
const 同图 = (m) => (m.map && !m.transparent && !(m.transmission > 0) && !m.alphaMap && !(m.emissive && m.emissiveIntensity > 0 && m.emissive.r + m.emissive.g + m.emissive.b > 0.01) && !m.userData.web_role && !特别.test(m.name) && (!m.vertexColors || /^合料_图/.test(m.name)) ? `图${m.map.uuid}|${m.side}|${m.alphaTest}` : '');
/** 一包里同样大小、同样格式的图叠成一摞（第几张写在坐标的第三个数里），几十种料一次画完。外景的镂空料不叠：影子那趟要认它自己的图 */
const 能叠 = (m, 哪) => { const t = m.map; return 哪 && t.isCompressedTexture && !t.isCompressedArrayTexture && t.mipmaps?.length && !t.channel && (哪 === '里' || !(m.alphaTest > 0)) ? ['摞', t.image.width, t.image.height, t.format, t.type, t.mipmaps.length, t.wrapS, t.wrapT, t.minFilter, t.magFilter, t.anisotropy, t.colorSpace, m.side, m.alphaTest].join() : ''; };
/** 还糊着的不叠：过一会儿要换成清楚的，叠了就换不动；分帧拼的时候半路换掉，还会拼坏 */
const 同大 = (m, 哪) => (m.map.userData.糊 ? '' : 能叠(m, 哪));
const 斜看 = (哪, 手机) => (哪 === '里' && 手机 ? 4 : 8);
function* 叠(L, 哪, 手机) { const t = L[0], n = []; for (let i = 0; i < t.mipmaps.length; i++) { const m = t.mipmaps[i], l = m.data.byteLength, d = new Uint8Array(l * L.length); for (let k = 0; k < L.length; k++) { const e = L[k].mipmaps[i].data; d.set(new Uint8Array(e.buffer, e.byteOffset, e.byteLength), k * l); if (l > 200000) yield; } n.push({ data: d, width: m.width, height: m.height }); yield; } const a = new THREE.CompressedArrayTexture(n, t.image.width, t.image.height, L.length, t.format, t.type); for (const k of ['wrapS', 'wrapT', 'minFilter', 'magFilter', 'anisotropy', 'colorSpace']) a[k] = t[k]; a.anisotropy = Math.max(斜看(哪, 手机), t.anisotropy); /* 斜着看清不清楚：外面 8；屋里电脑档 8、手机档 4，给手机留点余地 */ a.needsUpdate = true; return a; }
/** opts: keep(o) → 这个节点（连孩子）不合；金: 屋里的包，金属要记下来；chunk(x,z) → 分块名；light: 'basic' | 'lambert' | 'std'；group(o) → 另外分组（首屏包按块） */
export function mergeStatic(g, opts, cache) { const it = 合并慢(g, opts, cache); for (;;) { const r = it.next(); if (r.done) return r.value; } }
/** 一次读出一长条数，压过的照三维库的算式还原。z：每个点读几个数 */
const 尺 = new Map([[Int8Array, 127], [Uint8Array, 255], [Uint8ClampedArray, 255], [Int16Array, 32767], [Uint16Array, 65535], [Int32Array, 2147483647], [Uint32Array, 4294967295]]);
function 读(t, 从, n, z, D) {
  const A = t.isInterleavedBufferAttribute ? t.data.array : t.array, 步 = t.isInterleavedBufferAttribute ? t.data.stride : t.itemSize, 起 = (t.isInterleavedBufferAttribute ? t.offset : 0) + 从 * 步, s = t.normalized ? 尺.get(A.constructor) : 0;
  if (t.normalized && !s && A.constructor !== Float32Array) { for (let j = 0; j < n; j++) for (let k = 0; k < z; k++) D[j * z + k] = t.getComponent(从 + j, k); return D; }
  for (let j = 0, i = 起, o = 0; j < n; j++, i += 步, o += z) for (let k = 0; k < z; k++) D[o + k] = s ? Math.max(A[i + k] / s, -1) : A[i + k];
  return D;
}
/** 和上面一模一样，只是干一小段就停一停，好分到许多帧里做。可放：拼出来的形，传给显卡以后网页里那份可以放掉 */
export function* 合并慢(g, opts, cache) {
  const _v = new THREE.Vector3(), _m = new THREE.Matrix4(), _nm = new THREE.Matrix3(), _c = new THREE.Color(), 条0 = new Float64Array(9000); // 停着的时候别处也会合并，量具各用各的
  g.updateMatrixWorld(true); const inv = g.matrixWorld.clone().invert(), B = new Map(), 糊们 = new Map(), used = []; let before = 0, tris = 0;
  const walk = (o) => {
    if (!o.visible || opts.keep(o)) { o.traverse((q) => { if (q.isMesh && q.visible) before++; }); return; }
    if (o.isMesh && !o.isSkinnedMesh && !o.morphTargetInfluences && o.geometry?.attributes?.position && !Array.isArray(o.material)) { before++; used.push(o); }
    for (const c of o.children) walk(c);
  };
  const add = (o) => {
    const m = o.material, G = o.geometry, a = G.attributes, plain = isPlain(m); let lm, gr = false; for (let q = o; q && q !== g; q = q.parent) { if (lm === undefined && q.userData?.x_lm !== undefined) lm = q.userData.x_lm; if (q.userData?.x_ground) gr = true; }
    const hasLm = lm !== undefined && !!a.uv1, count = o.isInstancedMesh ? o.count : 1, extra = opts.group?.(o) || '';
    for (let i = 0; i < count; i++) {
      _m.copy(o.matrixWorld); if (o.isInstancedMesh) { const q = new THREE.Matrix4(); o.getMatrixAt(i, q); _m.multiply(q); } _m.premultiply(inv);
      if (!G.boundingSphere) G.computeBoundingSphere(); _v.copy(G.boundingSphere.center).applyMatrix4(_m);
      const 图 = opts.lite && !plain ? 同图(m) : '', 大 = 图 ? 同大(m, opts.叠) : '', mk = 大 || 图 ? 大 || 图 : plain ? (opts.lite ? '纯' : `纯${m.side}${m.metalness > 0.5 ? '金' : ''}${m.roughness < 0.45 ? '亮' : ''}`) : m.uuid;
      const key = [mk, hasLm ? lm : '', gr ? '地' : '', extra, opts.chunk?.(_v.x, _v.z) || ''].join('|');
      const t = 图 ? m.map : null; if (t && t.anisotropy > 1 && t.anisotropy < 2 && 能叠(m, opts.叠)) { const f = [t.anisotropy, t.wrapS, t.wrapT, m.side, m.alphaTest, key.slice(mk.length)].join(); (糊们.get(f) || 糊们.set(f, new Set()).get(f)).add(t); } // 眼前.js 给先糊后清的图各编了一个 1 点几的号，抄件同号；半路换清了，号也还在
      let b = B.get(key); if (b && plain && m.side) b.m = m; if (!b) { b = { m, plain, lm: hasLm ? lm : undefined, gr, extra, 图, 大, list: [], nv: 0, ni: 0, uv: false, uv1: hasLm, col: plain || !!图 }; B.set(key, b); }
      b.list.push({ G, M: _m.clone(), m }); b.nv += a.position.count; b.ni += G.index ? G.index.count : a.position.count; if (a.uv && !plain) b.uv = true; if (a.color && !plain && m.vertexColors) b.col = true;
    }
  };
  walk(g); yield; for (let i = 0; i < used.length; i++) { add(used[i]); if ((i & 31) === 31) yield; }
  for (const S of 糊们.values()) if (S.size > 1) for (const t of S) t.anisotropy = Math.max(斜看(opts.叠, opts.手机), t.anisotropy); // 以前这几张会叠成一摞，斜着看就清楚；现在不叠，也照样给，地面才不会比以前糊
  // 分块是为了镜头外的不画；一种材质总共没几个三角时，分了反而画的次数多，合回一块
  const fam = new Map(); for (const [k, b] of B) { const f = k.slice(0, k.lastIndexOf('|')); (fam.get(f) || fam.set(f, []).get(f)).push([k, b]); }
  for (const [f, l] of fam) if (l.length > 1 && l.reduce((s, [, b]) => s + b.ni, 0) < 3 * (opts.whole ?? 5000)) { const a = l[0][1]; for (const [k, b] of l.slice(1)) { a.list.push(...b.list); a.nv += b.nv; a.ni += b.ni; a.uv ||= b.uv; a.col ||= b.col; if (b.plain && b.m.side) a.m = b.m; B.delete(k); } void f; }
  const out = [];
  for (const [key, b] of B) {
    let 层 = null, 三 = null; if (b.大) { const 种 = new Map(); for (const q of b.list) { const t = q.m.map; if (!种.has(t.source.uuid)) 种.set(t.source.uuid, t); } if (种.size > 1 || new Set(b.list.map((q) => q.m.map.uuid)).size > 1) { 层 = new Map([...种.keys()].map((k, i) => [k, i])); b.摞 = yield* 叠([...种.values()], opts.叠, opts.手机); b.uv = false; 三 = new Float32Array(b.nv * 3); } }
    const P = new Float32Array(b.nv * 3), N = new Int8Array(b.nv * 4), U = b.uv ? new Float32Array(b.nv * 2) : null, U1 = b.uv1 ? new Float32Array(b.nv * 2) : null, C = b.col ? new Uint8Array(b.nv * 4) : null, I = b.nv > 65535 ? new Uint32Array(b.ni) : new Uint16Array(b.ni); let v = 0, k = 0, 积 = 0;
    for (const { G, M, m } of b.list) {
      const a = G.attributes, n = a.position.count, 四 = opts.金 && 是金(m) ? 204 : 255; _nm.getNormalMatrix(M); const flip = M.determinant() < 0;
      // 每个数怎么算和三维库一字不差，只是一次读一长条、直接算，不再一个点叫十几回函数
      const e = M.elements, q = _nm.elements, 有色 = C && a.color && m.vertexColors, 三阵 = 三 ? (m.map.matrixAutoUpdate && m.map.updateMatrix(), m.map.matrix.elements) : null, 第几 = 三 ? 层.get(m.map.source.uuid) : 0; if (C) { if (b.plain || b.图) _c.copy(m.color); else _c.setRGB(1, 1, 1); } const r0 = _c.r, g0 = _c.g, b0 = _c.b;
      const 点 = (i, 尾) => {
        const n = 尾 - i, p = 读(a.position, i, n, 3, 条0), o = v + i; for (let j = 0; j < n; j++) { const x = p[j * 3], y = p[j * 3 + 1], z = p[j * 3 + 2], w = 1 / (e[3] * x + e[7] * y + e[11] * z + e[15]), k = (o + j) * 3; P[k] = (e[0] * x + e[4] * y + e[8] * z + e[12]) * w; P[k + 1] = (e[1] * x + e[5] * y + e[9] * z + e[13]) * w; P[k + 2] = (e[2] * x + e[6] * y + e[10] * z + e[14]) * w; }
        if (a.normal) { const p = 读(a.normal, i, n, 3, 条0); for (let j = 0; j < n; j++) { const x = p[j * 3], y = p[j * 3 + 1], z = p[j * 3 + 2], X = q[0] * x + q[3] * y + q[6] * z, Y = q[1] * x + q[4] * y + q[7] * z, Z = q[2] * x + q[5] * y + q[8] * z, l = 1 / (Math.sqrt(X * X + Y * Y + Z * Z) || 1), k = (o + j) * 4; N[k] = X * l * 127; N[k + 1] = Y * l * 127; N[k + 2] = Z * l * 127; } } else for (let j = 0; j < n; j++) N[(o + j) * 4 + 1] = 127;
        const t = (U || 三) && a.uv ? 读(a.uv, i, n, 2, 条0) : null; if (U && t) for (let j = 0, k = o * 2; j < n * 2; j++) U[k + j] = t[j]; if (三) for (let j = 0; j < n; j++) { const x = t ? t[j * 2] : 0, y = t ? t[j * 2 + 1] : 0, k = (o + j) * 3; 三[k] = 三阵[0] * x + 三阵[3] * y + 三阵[6]; 三[k + 1] = 三阵[1] * x + 三阵[4] * y + 三阵[7]; 三[k + 2] = 第几; }
        if (U1) { const t = 读(a.uv1, i, n, 2, 条0); for (let j = 0, k = o * 2; j < n * 2; j++) U1[k + j] = t[j]; }
        if (C) { const c = 有色 ? 读(a.color, i, n, 3, 条0) : null, R = Math.min(255, Math.sqrt(r0) * 255), G = Math.min(255, Math.sqrt(g0) * 255), B = Math.min(255, Math.sqrt(b0) * 255); for (let j = 0; j < n; j++) { const k = (o + j) * 4; if (c) { C[k] = Math.min(255, Math.sqrt(r0 * c[j * 3]) * 255); C[k + 1] = Math.min(255, Math.sqrt(g0 * c[j * 3 + 1]) * 255); C[k + 2] = Math.min(255, Math.sqrt(b0 * c[j * 3 + 2]) * 255); } else { C[k] = R; C[k + 1] = G; C[k + 2] = B; } C[k + 3] = 四; } }
      }; for (let i = 0; i < n; i += 3000) { 点(i, Math.min(n, i + 3000)); if ((积 += Math.min(n, 3000)) > 3000) { 积 = 0; yield; } }
      const id = G.index, 号 = id && !id.isInterleavedBufferAttribute && !id.normalized ? id.array : null, cnt = id ? id.count : n; for (let i = 0; i < cnt; i += 3) { if (i && i % 30000 === 0) yield; const x = 号 ? 号[i] : id ? id.getX(i) : i, y = 号 ? 号[i + 1] : id ? id.getX(i + 1) : i + 1, z = 号 ? 号[i + 2] : id ? id.getX(i + 2) : i + 2; I[k++] = v + x; I[k++] = v + (flip ? z : y); I[k++] = v + (flip ? y : z); }
      v += n;
    }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(P, 3)); geo.setAttribute('normal', new THREE.BufferAttribute(N, 4, true)); if (U) geo.setAttribute('uv', new THREE.BufferAttribute(U, 2)); if (三) geo.setAttribute('uvl', new THREE.BufferAttribute(三, 3)); if (U1) geo.setAttribute('uv1', new THREE.BufferAttribute(U1, 2)); if (C) geo.setAttribute('color', new THREE.BufferAttribute(C, 4, true)); geo.setIndex(new THREE.BufferAttribute(I, 1)); if (opts.可放) geo.userData.可放 = true;
    const mesh = new THREE.Mesh(geo, opts.material(b, cache)); mesh.name = (b.extra ? b.extra + '_' : '') + '合并'; if (b.lm !== undefined) mesh.userData.x_lm = b.lm; mesh.userData.ground = b.gr; mesh.userData.key = key; mesh.matrixAutoUpdate = !!opts.moving; mesh.renderOrder = mesh.material.transparent ? 2 : 0; tris += I.length / 3; out.push(mesh); yield;
  }
  for (const o of used) { if (o.children.length) { const e = new THREE.Object3D(); e.name = o.name; e.userData = o.userData; e.position.copy(o.position); e.quaternion.copy(o.quaternion); e.scale.copy(o.scale); while (o.children.length) e.add(o.children[0]); o.parent.add(e); } o.removeFromParent(); }
  // 空筐删掉
  const prune = (o) => { for (const c of o.children.slice()) prune(c); if (!o.isMesh && !o.isLight && !o.isBone && !o.children.length && o !== g && !opts.keep(o) && !opts.alive?.(o)) o.removeFromParent(); }; prune(g);
  for (const m of out) g.add(m);
  return { before, after: out.length, tris };
}
const 位在 = new WeakMap(), 老算 = THREE.Object3D.prototype.updateMatrix;
/** 会动的件，每帧先看一眼挪没挪、转没转：没有就不重算。算出来的数和老办法一个不差 */
function 没动不算() {
  const p = this.position, q = this.quaternion, s = this.scale, e = this.matrix.elements; let c = 位在.get(this);
  if (c && !this.pivot && c.父 === this.parent && c[0] === p.x && c[1] === p.y && c[2] === p.z && c[3] === q._x && c[4] === q._y && c[5] === q._z && c[6] === q._w && c[7] === s.x && c[8] === s.y && c[9] === s.z && c[10] === e[0] && c[11] === e[5] && c[12] === e[10] && c[13] === e[12] && c[14] === e[13] && c[15] === e[14] && c[16] === e[1] && c[17] === e[2]) return;
  老算.call(this); if (!c) 位在.set(this, (c = new Float64Array(18))); c[0] = p.x; c[1] = p.y; c[2] = p.z; c[3] = q._x; c[4] = q._y; c[5] = q._z; c[6] = q._w; c[7] = s.x; c[8] = s.y; c[9] = s.z; c[10] = e[0]; c[11] = e[5]; c[12] = e[10]; c[13] = e[12]; c[14] = e[13]; c[15] = e[14]; c[16] = e[1]; c[17] = e[2]; c.父 = this.parent;
}
/** 别处单独问了这一件在哪（数远近、开门时都会问）：它自己先算好了，里头的还没跟上，记一笔，这一帧画之前接着往下算 */
function 单问(上, 下, 硬) { const 变 = 单问老.call(this, 上, 下, 硬); if (变 && !下) this.matrixWorldNeedsUpdate = true; return 变; }
const 单问老 = THREE.Object3D.prototype.updateWorldMatrix;
/** 不会动的件，位置只算一次：不在留名单里、不是骨头、没有动画、里头也没挂着会动的，都定住；整包藏着就整包不算，露出来那一帧照常往下算 */
export function 定住(g, 留) {
  const T = g.userData.tracks, L = new Set([g]), 走 = (o, 里) => { const 我 = 里 || 留.has(o.name) || o.isBone || o.isSkinnedMesh || !!T?.has(o.name) || !o.matrixAutoUpdate; let 下 = false; for (const c of o.children) if (走(c, 我)) 下 = true; if (!我 && !下) L.add(o); return 我 || 下; };
  走(g, false); for (const o of L) { o.updateMatrix(); o.matrixAutoUpdate = false; }
  const 慎 = (o) => { if (!o.isBone && !o.isSkinnedMesh && !Object.hasOwn(o, 'updateMatrix')) { o.updateMatrix = 没动不算; o.updateWorldMatrix = 单问; } for (const c of o.children) 慎(c); }; for (const o of L) for (const c of o.children) if (!L.has(c)) 慎(c); // 门、木马、小车：没动的这一帧就不重算，它里头的也跟着省
  // 以前每帧把几千件从头到脚走一遍，只为看看有没有谁动过。现在定住的排成一条单子扫一眼，会动的才往下算；有谁被挪过、挂了新东西，它那一支照老办法算
  const 静 = [], 动 = [], 理 = (o) => { 静.push(o); for (const c of o.children) if (L.has(c)) 理(c); else 动.push(c); }; 理(g); const 数 = 静.map((o) => o.children.length), n = 静.length, 算 = g.updateMatrixWorld; let 头 = true;
  g.updateMatrixWorld = function (f) {
    if (!this.visible && !f) return; if (f || 头) { 头 = false; 算.call(this, f); return; }
    for (let i = 0; i < n; i++) { const o = 静[i]; if (o.matrixWorldNeedsUpdate || o.matrixAutoUpdate || o.children.length !== 数[i]) { if (i) o.updateMatrixWorld(false); else { 算.call(this, false); return; } } }
    for (let i = 0; i < 动.length; i++) if (动[i].parent) 动[i].updateMatrixWorld(false);
  };
}

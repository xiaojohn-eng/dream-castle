// 读一个 GLB：只取节点、网格位置、extras，不解贴图。给算碰撞、查门用。源块（blender/out）没有压缩；
// 线上包用了 meshopt 压缩，也认（用 three 自带的解码器）。
import fs from 'node:fs';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const CT = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const NC = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const NORM = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };

const mul = (a, b) => { const o = new Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
const trs = (t = [0, 0, 0], q = [0, 0, 0, 1], s = [1, 1, 1]) => {
  const [x, y, z, w] = q, x2 = x + x, y2 = y + y, z2 = z + z, xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2, wx = w * x2, wy = w * y2, wz = w * z2;
  return [(1 - yy - zz) * s[0], (xy + wz) * s[0], (xz - wy) * s[0], 0, (xy - wz) * s[1], (1 - xx - zz) * s[1], (yz + wx) * s[1], 0, (xz + wy) * s[2], (yz - wx) * s[2], (1 - xx - yy) * s[2], 0, t[0], t[1], t[2], 1];
};

export async function readGlb(file) {
  await MeshoptDecoder.ready;
  const fd = fs.openSync(file, 'r'); const head = Buffer.alloc(20); fs.readSync(fd, head, 0, 20, 0);
  const jl = head.readUInt32LE(12); const jb = Buffer.alloc(jl); fs.readSync(fd, jb, 0, jl, 20);
  const J = JSON.parse(jb.toString('utf8')); const binAt = 20 + jl + 8;
  const read = (off, len) => { const b = Buffer.alloc(len); fs.readSync(fd, b, 0, len, binAt + off); return b; };
  const bvCache = new Map();
  const view = (i) => {
    if (bvCache.has(i)) return bvCache.get(i);
    const v = J.bufferViews[i], c = v.extensions?.EXT_meshopt_compression || v.extensions?.KHR_meshopt_compression; let b;
    if (c) { const src = read(c.byteOffset || 0, c.byteLength), out = new Uint8Array(c.count * c.byteStride); MeshoptDecoder.decodeGltfBuffer(out, c.count, c.byteStride, new Uint8Array(src.buffer, src.byteOffset, src.length), c.mode, c.filter); b = { d: Buffer.from(out.buffer), stride: c.byteStride }; } else b = { d: read(v.byteOffset || 0, v.byteLength), stride: v.byteStride };
    bvCache.set(i, b); return b;
  };
  const acc = (i) => {
    const a = J.accessors[i], T = CT[a.componentType], n = NC[a.type], bs = T.BYTES_PER_ELEMENT;
    const out = new Float64Array(a.count * n); if (a.bufferView == null) return { v: out, n, count: a.count };
    const { d, stride } = view(a.bufferView), st = stride || bs * n, o0 = a.byteOffset || 0, k = a.normalized ? NORM[a.componentType] : 1;
    const dv = new DataView(d.buffer, d.byteOffset, d.length);
    const g = { 5120: 'getInt8', 5121: 'getUint8', 5122: 'getInt16', 5123: 'getUint16', 5125: 'getUint32', 5126: 'getFloat32' }[a.componentType];
    for (let e = 0; e < a.count; e++) for (let c = 0; c < n; c++) out[e * n + c] = dv[g](o0 + e * st + c * bs, true) / k;
    return { v: out, n, count: a.count };
  };
  const nodes = [], par = new Array(J.nodes.length).fill(-1);
  J.nodes.forEach((n, i) => (n.children || []).forEach((c) => { par[c] = i; }));
  const W = new Array(J.nodes.length);
  const world = (i) => { if (W[i]) return W[i]; const n = J.nodes[i], m = n.matrix || trs(n.translation, n.rotation, n.scale); return (W[i] = par[i] < 0 ? m : mul(world(par[i]), m)); };
  const geoCache = new Map();
  const geom = (mi) => {
    if (geoCache.has(mi)) return geoCache.get(mi);
    const P = [], I = []; const mats = [];
    for (const p of J.meshes[mi].primitives) {
      if ((p.mode ?? 4) !== 4) continue;
      const a = acc(p.attributes.POSITION), base = P.length / 3; for (let k = 0; k < a.v.length; k++) P.push(a.v[k]);
      if (p.indices != null) { const x = acc(p.indices).v; for (let k = 0; k < x.length; k++) I.push(base + x[k]); } else for (let k = 0; k < a.count; k++) I.push(base + k);
      mats.push(J.materials?.[p.material]?.name || '');
    }
    const g = { P, I, mats }; geoCache.set(mi, g); return g;
  };
  J.nodes.forEach((n, i) => {
    const inst = n.extensions?.EXT_mesh_gpu_instancing; let list = null;
    if (inst) { const t = inst.attributes.TRANSLATION != null && acc(inst.attributes.TRANSLATION), r = inst.attributes.ROTATION != null && acc(inst.attributes.ROTATION), s = inst.attributes.SCALE != null && acc(inst.attributes.SCALE); const c = (t || r || s).count; list = []; for (let e = 0; e < c; e++) list.push(trs(t ? [...t.v.slice(e * 3, e * 3 + 3)] : undefined, r ? [...r.v.slice(e * 4, e * 4 + 4)] : undefined, s ? [...s.v.slice(e * 3, e * 3 + 3)] : undefined)); }
    const chain = []; for (let q = i; q >= 0; q = par[q]) chain.push(J.nodes[q]);
    nodes.push({ i, name: n.name || '', extras: n.extras || {}, up: chain, parent: par[i], world: world(i), mesh: n.mesh, meshName: n.mesh != null ? J.meshes[n.mesh].name || '' : '', tris: n.mesh != null ? J.meshes[n.mesh].primitives.reduce((s, p) => s + (p.indices != null ? J.accessors[p.indices].count : J.accessors[p.attributes.POSITION].count) / 3, 0) : 0, bb: n.mesh != null ? J.meshes[n.mesh].primitives.map((p) => J.accessors[p.attributes.POSITION]) : null, inst: list });
  });
  return { J, nodes, geom, mul, close: () => fs.closeSync(fd) };
}
/** 世界坐标的三角：一个节点（含实例）逐份返回 {P:Float64Array, I} */
export function* worldGeoms(G, n) {
  if (n.mesh == null) return; const g = G.geom(n.mesh);
  for (const L of n.inst || [null]) {
    const M = L ? G.mul(n.world, L) : n.world, P = new Float64Array(g.P.length);
    for (let k = 0; k < g.P.length; k += 3) { const x = g.P[k], y = g.P[k + 1], z = g.P[k + 2]; P[k] = M[0] * x + M[4] * y + M[8] * z + M[12]; P[k + 1] = M[1] * x + M[5] * y + M[9] * z + M[13]; P[k + 2] = M[2] * x + M[6] * y + M[10] * z + M[14]; }
    yield { P, I: g.I, mats: g.mats };
  }
}

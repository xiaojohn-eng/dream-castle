// 围墙外的远景（第 5 版）：草地、一圈树林、田块、大门外的路。和照片那边照同一张纸条：渲染/远景约定.md。
// 都是现算的，只用一张树影图（桌面 47 KB、手机 15 KB）。远处三层山画在天空里（look.js）。省电档不开。
// 坐标：three 的 x = 东，z = 南（项目的 −y）
import * as THREE from 'three';
import treesD from './env/trees.d.webp?url';
import treesM from './env/trees.m.webp?url';

export const FAR = {
  center: [0, -14],
  bounds: [-130, -140, 130, 112], // 围墙 x0、z0、x1、z1
  half: [9.5, 8.57, 5.31], // 大白蜡、大橡树、中橡树：树影图每格半边多少米（原大：高 18、16、10 米）
  cell: [1, 0, 2], // 在树影图里是第几格
  mix: [0.40, 0.72, 1], // 4 : 3 : 3
  // 三层山，离 1500、2300、3500 米；从北顺时针每 30 度一个高度（米）
  ridge: [[71, 137, 279], [45, 114, 224], [46, 85, 209], [46, 81, 197], [37, 55, 120], [25, 46, 124], [14, 39, 79], [18, 44, 97], [42, 81, 219], [61, 163, 311], [67, 191, 401], [66, 232, 387]],
};
const smooth = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const h2 = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
const vn = (x, y) => { const i = Math.floor(x), j = Math.floor(y); let u = x - i, v = y - j; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v); return (h2(i, j) * (1 - u) + h2(i + 1, j) * u) * (1 - v) + (h2(i, j + 1) * (1 - u) + h2(i + 1, j + 1) * u) * v; };
const fbm = (x, y, s, seed) => { x = x / s + seed * 17.3; y = y / s - seed * 9.1; return (vn(x, y) * 0.53 + vn(x * 2.1 + 7, y * 2.1) * 0.27 + vn(x * 4.3, y * 4.3 + 3) * 0.2) * 2 - 1; }; // −1 到 1
const outside = (x, z) => { const [a, b, c, d] = FAR.bounds; return Math.hypot(Math.max(a - x, 0, x - c), Math.max(b - z, 0, z - d)); };
/** 大门外的路：先直 90 米，再慢慢弯 */
const roadX = (z) => { const t = Math.max(0, z - 201); return 55 * Math.sin(t / 230) * smooth(0, 160, t); };

export function height(x, z) {
  const d = outside(x, z); if (d <= 0) return 0;
  let h = smooth(12, 150, d) * 2.4 * fbm(x, z, 85, 1) + smooth(180, 1200, d) * 20 * fbm(x, z, 430, 2) + Math.max(0, d - 150) * 0.011;
  if (z > 111) { const w = 1 - smooth(9, 42, Math.abs(x - roadX(z))); h = h * (1 - w) + w * (Math.max(0, d - 150) * 0.011 + smooth(180, 1200, d) * 8 * fbm(0, z, 430, 2)); }
  return h;
}

/** 种树：和照片那边同样的规矩（18–150 米一圈，有密有空；330–1150 米田埂上一丛丛） */
function plant(small) {
  let s = 20261222; const r = () => ((s = (s * 16807) % 2147483647) / 2147483647), u = (a, b) => a + (b - a) * r();
  const cell = new Map(), out = [], K = (i, j) => i * 4096 + j;
  const put = (x, z, k, sc, gap) => {
    const kx = Math.floor(x / 8) + 1024, kz = Math.floor(z / 8) + 1024;
    for (let i = kx - 1; i < kx + 2; i++) for (let j = kz - 1; j < kz + 2; j++) for (const [a, b, g] of cell.get(K(i, j)) || []) if ((a - x) ** 2 + (b - z) ** 2 < Math.min(gap, g) ** 2) return;
    const q = K(kx, kz); cell.has(q) ? cell.get(q).push([x, z, gap]) : cell.set(q, [[x, z, gap]]); out.push([x, z, k, sc]);
  };
  const pick = () => { const e = r(); return FAR.mix.findIndex((c) => e <= c); };
  for (let n = 0; n < (small ? 15000 : 45000); n++) {
    const x = u(-285, 285), z = u(-295, 267), d = outside(x, z);
    if (d < 18 || d > 152 || (z > 105 && Math.abs(x - roadX(z)) < 13)) continue;
    const w = fbm(x, z, 58, 5) * 1.15 + 0.34 + 0.20 * smooth(40, 95, d) - 0.35 * smooth(105, 152, d);
    if (r() > Math.max(0, Math.min(1, w * 1.7))) continue;
    if ((d < 34 || w < 0.28) && r() < 0.65) put(x, z, 2, u(0.32, 0.75), 3.6);
    else { const k = pick(); put(x, z, k, r() < 0.7 ? u(0.58, 1.02) : u(0.95, 1.28), k < 2 ? 7.2 : 5); }
  }
  for (let n = 0; n < 150; n++) {
    const a = u(0, 6.283), d0 = u(330, 1150), cx = Math.cos(a) * d0, cz = -14 - Math.sin(a) * d0, dr = u(0, Math.PI);
    if (cz > 105 && Math.abs(cx - roadX(cz)) < 45) continue;
    for (let i = 3 + Math.floor(r() * 11); i > 0; i--) { const t = u(-55, 55), x = cx + Math.cos(dr) * t + u(-7, 7), z = cz + Math.sin(dr) * t + u(-7, 7); if (outside(x, z) > 165) put(x, z, pick(), u(0.7, 1.25), 5); }
  }
  return out;
}

const groundVert = /* glsl */`varying vec3 vW; varying vec3 vNo; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vNo = normal; gl_Position = projectionMatrix * viewMatrix * w; }`;
const groundFrag = (PARS) => /* glsl */`varying vec3 vW; varying vec3 vNo; uniform sampler2D uShade; uniform vec4 uHole[4]; ${PARS}
float hh(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void main(){
  vec2 p = vW.xz; float L = distance(cameraPosition, vW); vec2 o2 = max(max(vec2(-130.0, -140.0) - p, p - vec2(130.0, 112.0)), 0.0); float od = length(o2);
  vec4 a = texture2D(uNoise, p * 0.0043), b = texture2D(uNoise, p * 0.027 + 0.3), c = texture2D(uNoise, p * 0.115 + 0.7);
  vec3 col, sh = texture2D(uShade, (p - vec2(0.0, -14.0)) / 640.0 + 0.5).rgb;
  if (od <= 0.0) { // 围墙里：只是垫在石板底下的碎石，补接缝；水池、房子的坑不垫
    if (length((p - vec2(52.0, -100.0)) / vec2(20.0, 11.0)) < 0.97) discard;
    for (int i = 0; i < 4; i++) if (abs(p.x - uHole[i].x) < uHole[i].z && abs(p.y - uHole[i].y) < uHole[i].w) discard;
    col = vec3(0.33, 0.30, 0.25) * (0.8 + 0.3 * b.r);
  } else {
    // 近处草地：深绿、嫩绿、发黄的大片混着
    vec3 g = mix(vec3(0.048, 0.080, 0.018), vec3(0.082, 0.114, 0.028), smoothstep(0.30, 0.65, b.g)); g = mix(g, vec3(0.150, 0.134, 0.052), smoothstep(0.46, 0.80, a.b * 0.55 + b.r * 0.45) * 0.75);
    vec3 gt = texture2D(uGrass, p * 0.46).rgb; g *= mix(vec3(1.0), clamp(gt * gt / uGrassAvg, 0.0, 2.6), 0.85 * exp(-L * 0.02)) * (0.84 + 0.32 * c.r);
    // 田：一块约 210 × 135 米，斜 20 度，中间是深色田埂
    vec2 q = mat2(0.9397, -0.3420, 0.3420, 0.9397) * p + (a.rg - 0.5) * 26.0; float row = floor(q.y / 135.0); vec2 f = vec2(q.x / 210.0 + 0.37 * row, q.y / 135.0); vec2 id = floor(f), e = fract(f); float hid = hh(id + 3.0);
    vec3 F = hid < 0.24 ? vec3(0.215, 0.180, 0.070) : hid < 0.52 ? vec3(0.048, 0.086, 0.020) : hid < 0.82 ? vec3(0.092, 0.135, 0.034) : vec3(0.135, 0.095, 0.060);
    float rw = sin((hh(id) < 0.5 ? q.x : q.y) * 1.3); F *= (0.72 + 0.3 * a.r + 0.26 * b.g) * (1.0 + 0.10 * rw * exp(-L * 0.004));
    vec2 ed = min(e, 1.0 - e) * vec2(210.0, 135.0); F = mix(vec3(0.026, 0.044, 0.014) * (0.6 + 0.9 * c.g), F, smoothstep(1.5 + 5.0 * b.a, 4.5 + 6.0 * b.a, min(ed.x, ed.y)));
    col = mix(g, F, smoothstep(160.0, 225.0, od + (b.b - 0.5) * 40.0));
    if (p.y > 111.0) { float t = max(0.0, p.y - 201.0), rx = 55.0 * sin(t / 230.0) * smoothstep(0.0, 160.0, t), rd = abs(p.x - rx); // 大门外 6 米宽的石板路
      vec2 st = vec2(p.x - rx, p.y + 0.05 * (c.b - 0.5)) / vec2(0.8, 0.5); st.x = st.x * (0.86 + 0.30 * hh(vec2(floor(st.y), 7.0))) + hh(vec2(floor(st.y), 2.0)); // 每排石板宽窄、错缝都不一样
       vec2 sf = min(fract(st), 1.0 - fract(st)); float j = mix(1.0, smoothstep(0.0, 0.045, min(sf.x, sf.y * 0.8)), exp(-L * 0.03));
      col = mix(vec3(0.33, 0.31, 0.27) * (0.70 + 0.30 * hh(floor(st)) * exp(-L * 0.02) + 0.22 * b.r + 0.16 * c.a) * mix(0.55, 1.0, j), col, smoothstep(2.95, 3.08, rd)); }
  }
  vec3 n = normalize(vNo); float shade = od > 0.0 ? sh.r : 0.0;
  vec3 lit = uSunC * max(dot(n, uSunD), 0.0) * 0.318 * (1.0 - shade) + (uHazeA * 0.62 + vec3(0.02)) * (0.6 + 0.4 * n.y) * uAmb * (1.0 - 0.20 * shade);
  col *= lit; vec3 hd = vW - cameraPosition; float hl = length(hd);
  gl_FragColor = vec4(mix(col, lookHaze(hd / hl), 1.0 - exp(-pow(hl * uHazeD, 1.25))), 1.0);
  gl_FragColor.rgb *= uInK;
#include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const treeVert = /* glsl */`uniform float uNearCut; attribute vec4 aP; attribute vec4 aQ; varying vec2 vUv; varying vec3 vW, vR, vU, vF; varying vec4 vQ; varying vec2 vC;
void main(){
  vec3 base = aP.xyz; float s = aP.w * smoothstep(uNearCut * 0.88, uNearCut, distance(cameraPosition, base) + 0.01); vec3 f = normalize(cameraPosition - (base + vec3(0.0, s, 0.0)));
  vec3 r = normalize(vec3(f.z, 0.0, -f.x)); vec3 u = normalize(mix(vec3(0.0, 1.0, 0.0), cross(f, r), 0.55));
  vec2 q = position.xy; float m = aQ.y > 0.5 ? -1.0 : 1.0;
  vec3 w = base + r * q.x * s + u * (q.y + 1.0) * s - vec3(0.0, 0.25, 0.0);
  vUv = vec2((aQ.x + 0.5 + 0.5 * q.x * m * 0.992) * 0.25, 0.5 + 0.5 * q.y); vC = q; vW = w; vR = r; vU = u; vF = f; vQ = aQ;
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
}`;
const treeFrag = (PARS) => /* glsl */`uniform sampler2D uTrees; uniform float uGarden; varying vec2 vUv; varying vec3 vW, vR, vU, vF; varying vec4 vQ; varying vec2 vC; ${PARS}
void main(){
  vec4 t = texture2D(uTrees, vUv); vec2 px = vUv * vec2(textureSize(uTrees, 0)); vec2 dx = dFdx(px), dy = dFdy(px);
  float al = t.a * (1.0 + max(0.0, 0.5 * log2(max(dot(dx, dx), dot(dy, dy)))) * 0.25);
  if (al < 0.45) discard;
  vec3 alb = t.rgb * t.rgb; alb = mix(vec3(dot(alb, vec3(0.3, 0.6, 0.1))), alb, 0.80) * (vQ.z < 0.30 ? vec3(0.50, 0.62, 0.50) : vQ.z < 0.52 ? vec3(0.70, 0.78, 0.74) : vQ.z < 0.80 ? vec3(0.76, 0.80, 0.52) : vQ.z < 0.95 ? vec3(1.02, 0.92, 0.50) : vec3(0.72, 0.50, 0.44)) * (0.62 + 0.42 * vQ.w); // 比园子里的树深一点、灰一点
  float bark = smoothstep(0.96, 1.10, t.r / max(t.g, 0.02)) * smoothstep(-0.05, -0.45, vC.y); alb = mix(alb, vec3(0.135, 0.112, 0.088) * (0.6 + 0.8 * t.g), bark); // 树干是灰褐色，不是黑的
  alb *= mix(vec3(1.0), vec3(1.14, 1.24, 1.06), uGarden); // 园子里的树比外面亮一点、绿一点
  vec3 n = normalize(vR * vC.x * 0.95 + vU * (vC.y * 0.9 + 0.1) + vF * 0.65 + (t.g - 0.45) * 0.9 * vU);
  float d = dot(n, uSunD); vec3 lit = uSunC * (max(d, 0.0) * 0.30 + 0.03 * max(d + 0.45, 0.0)) + (uHazeA * 0.60 + vec3(0.02)) * (0.45 + 0.55 * clamp(n.y * 0.5 + 0.5, 0.0, 1.0)) * uAmb;
  lit += uSunC * vec3(0.10, 0.11, 0.03) * pow(max(dot(-vF, uSunD), 0.0), 3.0); // 逆光时叶子透一点亮
  vec3 col = alb * lit * mix(0.74, 1.0, max(bark * 0.5, smoothstep(-0.95, 0.10, vC.y)));
  vec3 hd = vW - cameraPosition; float hl = length(hd);
  gl_FragColor = vec4(mix(col, lookHaze(hd / hl), 1.0 - exp(-pow(hl * uHazeD, 1.25))), 1.0);
  gl_FragColor.rgb *= 1.0 + (uInK - 1.0) * 1.4;
#include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export class Far {
  constructor(look, PARS) {
    this.look = look; this.small = look.small; this.PARS = PARS; this.g = new THREE.Group(); this.g.name = '远景'; this.g.visible = false; look.v.scene.add(this.g);
    this.list = plant(this.small);
    this.cv = document.createElement('canvas'); this.cv.width = this.cv.height = this.small ? 512 : 1024;
    this.shade = new THREE.CanvasTexture(this.cv); this.shade.flipY = false; this.shade.colorSpace = THREE.NoColorSpace; this.shade.anisotropy = 4;
    this.U = { ...look.U, uAmb: { value: 1 }, uNearCut: { value: 0 }, uGarden: { value: 0 }, uTrees: { value: null } };
    const hole = [[0, -67.2, 15.0, 9.1], [19, -65, 3.0, 5.0], [0, -13, 0.01, 0.01], [0, -14, 0.01, 0.01]].map((h) => new THREE.Vector4(...h)); // 水池不垫：中心 x、z，半宽 x、z（房子没有地下室，底下垫着；屋里还没下完时不会透出天空）
    const mat = new THREE.ShaderMaterial({ vertexShader: groundVert, fragmentShader: groundFrag('uniform float uAmb;' + PARS), uniforms: { ...this.U, uShade: { value: this.shade }, uHole: { value: hole } }, fog: false });
    this.ground = new THREE.Mesh(this.terrain(), mat); this.ground.frustumCulled = false; this.g.add(this.ground);
    this.old = []; Object.values(look.v.pk?.groups || {}).forEach((g) => g.traverse((o) => this.adopt(o)));
  }
  /** 庄园里还没换成带叶子的旧方块树：树冠只留影子，画面换成和外圈一样的树。新模型进来就不认它了 */
  adopt(o) {
    const g = o.geometry, m = o.material; if (!o.isInstancedMesh || !/树冠叶面|白桦叶面|果树叶面/.test(m.name) || m.alphaTest > 0 || m.transparent || (g.index || g.attributes.position).count > 270 || this.old.some((e) => e.o === o)) return;
    g.boundingBox || g.computeBoundingBox(); o.updateWorldMatrix(true, false); const P = [], Q = [], M = new THREE.Matrix4(), b = new THREE.Box3();
    for (let i = 0; i < o.instanceMatrix.count; i++) { o.getMatrixAt(i, M); b.copy(g.boundingBox).applyMatrix4(M.premultiply(o.matrixWorld)); const x = (b.min.x + b.max.x) / 2, z = (b.min.z + b.max.z) / 2; P.push(x, 0, z, b.max.y * 0.54); Q.push(/树冠/.test(m.name) ? i % 2 : 2, h2(x, 3) > 0.5 ? 1 : 0, 0.55 + 0.38 * h2(z, x), 0.6 + 0.4 * h2(x, z)); }
    const ghost = m.clone(); ghost.colorWrite = false; ghost.depthWrite = false; ghost.name = '旧树冠_只留影子'; const card = this.cards(P, Q, { ...this.U, uNearCut: { value: 0 }, uGarden: { value: 1 } }); o.add(card);
    const trunk = o.parent?.children.find((t) => t !== o && t.isInstancedMesh && /树皮/.test(t.material.name) && t.instanceMatrix.count === o.instanceMatrix.count && o.name.startsWith(t.name)); // 旧树干也只留影子，不和新树干叠在一起
    this.old.push({ o, m, ghost, card, trunk, bark: trunk?.material }); this.swap(this.look.on);
  }
  swap(on) { const k = on && !!this.wood; for (const e of this.old) { e.card.visible = k; e.o.material = k ? e.ghost : e.m; if (e.trunk) e.trunk.material = k ? e.ghost : e.bark; } }
  cards(P, Q, uniforms) {
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
    g.setAttribute('aP', new THREE.InstancedBufferAttribute(new Float32Array(P), 4)); g.setAttribute('aQ', new THREE.InstancedBufferAttribute(new Float32Array(Q), 4)); g.instanceCount = P.length / 4;
    const w = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: treeVert, fragmentShader: treeFrag('uniform float uAmb;' + this.PARS), uniforms, side: THREE.DoubleSide, fog: false })); w.frustumCulled = false; return w;
  }
  /** 树林投在草地上的影子：按太阳方向现画一张（换时段重画），太阳低时最多拉 45 米 */
  shadows(D) {
    const c = this.cv, n = c.width, k = n / 640, x = c.getContext('2d'); x.globalCompositeOperation = 'source-over'; x.fillStyle = '#000'; x.fillRect(0, 0, n, n);
    const l = Math.hypot(D.x, D.z) || 1, dx = -D.x / l, dz = -D.z / l, a = Math.atan2(dz, dx), T = l / Math.max(0.05, D.y); x.fillStyle = 'rgba(255,0,0,0.62)';
    for (const [px, pz, kind, s] of this.list) {
      if (Math.abs(px) > 300 || Math.abs(pz + 14) > 300) continue; const h = FAR.half[kind] * s, far = Math.min(45, h * 1.25 * T), w = h * 0.8;
      x.beginPath(); x.ellipse((px + dx * far + 320) * k, (pz + dz * far + 14 + 320) * k, Math.max(w, Math.min(45, h * T) * 0.6) * k, w * k, a, 0, 6.2832); x.fill();
    }
    this.shade.needsUpdate = true;
  }
  terrain() {
    const seg = this.small ? 112 : 200, rs = [0, 100, 128]; while (rs[rs.length - 1] < 2300) { const q = rs[rs.length - 1]; rs.push(q < 420 ? q + (this.small ? 22 : 12) : q * (this.small ? 1.14 : 1.08)); }
    const pos = [], ix = []; const [cx, cz] = FAR.center;
    rs.forEach((r) => { for (let k = 0; k < seg; k++) { const a = (k / seg) * Math.PI * 2, x = cx + Math.cos(a) * r, z = cz + Math.sin(a) * r; pos.push(x, height(x, z) - 0.12, z); } });
    for (let i = 0; i < rs.length - 1; i++) for (let k = 0; k < seg; k++) { const a = i * seg + k, b = i * seg + ((k + 1) % seg), c = a + seg, d = b + seg; ix.push(a, b, c, b, d, c); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(ix); g.computeVertexNormals(); return g;
  }
  /** 树影图空闲时再下 */
  async trees() {
    if (this.tr) return this.tr;
    return (this.tr = this.look.tex(this.small ? treesM : treesD, true).then((t) => {
      if (!t || this.look.v.disposed) return;
      t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; this.U.uTrees.value = t; t.anisotropy = 2;
      const P = [], Q = []; for (const [x, z, k, s] of this.list) { P.push(x, height(x, z), z, FAR.half[k] * s); Q.push(FAR.cell[k], h2(x, 3) > 0.5 ? 1 : 0, h2(x * 0.9, z * 2.1), h2(z * 0.7, x * 1.9)); }
      this.wood = this.cards(P, Q, this.U); this.g.add(this.wood); this.swap(this.look.on); this.count = P.length / 4;
    }));
  }
  /** 总览时把镜头和庄园之间、挡视线的树收下去，转到低处也看得见城堡 */
  update(v, dist) { this.U.uNearCut.value = v.mode === 'overview' ? Math.min(150, dist * 0.7) : 0; }
  dispose() { this.shade.dispose(); this.U.uTrees.value?.dispose(); this.g.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); }); }
}

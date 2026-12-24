// 画质（第 5 版）：真实天空照片、同一片天空的反光、远处的薄雾、真草、会反光的水、透光的树叶、整座庄园的影子。
// 省电档不走这里（uLook = 0，材质和灯都还原），其余档位都走。所有图都在自己站里，天空按「白天 / 傍晚 / 夜晚」用到才下。
import * as THREE from 'three';
import skyDayD from './env/sky-day.d.webp?url';
import skyDayM from './env/sky-day.m.webp?url';
import skyDuskD from './env/sky-dusk.d.webp?url';
import skyDuskM from './env/sky-dusk.m.webp?url';
import skyNightD from './env/sky-night.d.webp?url';
import skyNightM from './env/sky-night.m.webp?url';
import grassD from './env/grass.d.webp?url';
import grassM from './env/grass.m.webp?url';
import { Far, FAR } from './far.js';
import { NearGrass } from './near.js';
import { ONE, FILL, DARK, ROOM, LIFT, ink, inHouse } from './indoor.js';
import { 接光, 哪路, 玻璃着色 } from '../game/玻璃.js';

const ROWS = 0.515625; // 天空图只存了地平线以上（外加一点点），占整张全景高度的比例
const D2R = Math.PI / 180;
// az：太阳在天空图里的方位（度）；sun：太阳方向（three 坐标），仰角和图里的太阳一样高，方位照原来的灯
const SKY = {
  day: { d: skyDayD, m: skyDayM, az: 214.26, dir: [-60, -50, 47.9], gain: [1.0, 1.02, 1.06], hazeA: [0.42, 0.56, 0.80], hazeB: [0.22, 0.18, 0.10], dens: 0.00027, sun: 0xffeccf, sunI: 4.8, env: 0.46, hemiK: 0.12, disc: 1, lit: 1, glow: 0, amb: 1.5, fill: 0.34 },
  dusk: { d: skyDuskD, m: skyDuskM, az: 218.5, dir: [-120, -40, 9.5], gain: [1.05, 0.92, 0.95], hazeA: [0.30, 0.26, 0.35], hazeB: [1.05, 0.47, 0.13], dens: 0.00042, sun: 0xffa05a, sunI: 5.6, env: 0.95, hemiK: 0.2, disc: 0.7, lit: 0.5, glow: 0.55, amb: 1.6, fill: 0.26 },
  night: { d: skyNightD, m: skyNightM, az: 209.4, dir: [60, 40, 48], gain: [0.10, 0.155, 0.30], hazeA: [0.034, 0.054, 0.115], hazeB: [0.03, 0.04, 0.07], dens: 0.0006, sun: 0xa9bcff, sunI: 1.15, env: 1.7, hemiK: 1.6, disc: 0.12, lit: 0.09, glow: 1, amb: 1.5, fill: 0.10, add: [0.020, 0.034, 0.082], ridge: 0.42 },
};

// ---------- 小图：噪声、水波，都是现算的，不用下 ----------
function rng(s) { return () => ((s = Math.imul(s ^ (s >>> 15), s | 1), s ^= s + Math.imul(s ^ (s >>> 7), s | 61), (s ^ (s >>> 14)) >>> 0) / 4294967296); }
function noiseTex(n = 256) {
  const r = rng(20261222), out = new Uint8Array(n * n * 4);
  for (let c = 0; c < 4; c++) {
    const acc = new Float32Array(n * n); let amp = 1, tot = 0;
    for (let f = c === 3 ? 32 : 4 << (c % 2); f <= (c === 3 ? 128 : 64); f *= 2) {
      const g = Float32Array.from({ length: f * f }, r);
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
        const gx = (x / n) * f, gy = (y / n) * f, x0 = Math.floor(gx), y0 = Math.floor(gy);
        let u = gx - x0, v = gy - y0; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v);
        const a = g[y0 * f + x0], b = g[y0 * f + ((x0 + 1) % f)], d = g[((y0 + 1) % f) * f + x0], e = g[((y0 + 1) % f) * f + ((x0 + 1) % f)];
        acc[y * n + x] += amp * (a + (b - a) * u + (d - a) * v + (a - b - d + e) * u * v);
      }
      tot += amp; amp *= 0.55;
    }
    for (let i = 0; i < n * n; i++) out[i * 4 + c] = Math.max(0, Math.min(255, ((acc[i] / tot - 0.5) * 1.7 + 0.5) * 255));
  }
  return finish(new THREE.DataTexture(out, n, n, THREE.RGBAFormat));
}
function waveTex(n = 256) {
  const r = rng(77), W = [];
  for (let i = 0; i < 46; i++) { const a = r() * 6.283, k = 2 + Math.pow(r(), 1.6) * 26, x = Math.round(Math.cos(a) * k), y = Math.round(Math.sin(a) * k); if (x || y) W.push([x, y, r() * 6.283, 1 / Math.pow(Math.hypot(x, y), 0.9)]); }
  // 一个波横竖拆开算：cos(横+竖) = cos横·cos竖 − sin横·sin竖。横的一行一张小表，三百万次余弦变成几万次，出来的图一个字节不差
  const gx = new Float64Array(n * n), gy = new Float64Array(n * n), cx = new Float64Array(n), sx = new Float64Array(n);
  for (const [kx, ky, ph, am] of W) { for (let x = 0; x < n; x++) { const q = ((kx * x) / n) * 6.2831853; cx[x] = Math.cos(q); sx[x] = Math.sin(q); } for (let y = 0, i = 0; y < n; y++) { const q = ((ky * y) / n) * 6.2831853 + ph, c = Math.cos(q) * am, s = Math.sin(q) * am; for (let x = 0; x < n; x++, i++) { const v = cx[x] * c - sx[x] * s; gx[i] += v * kx; gy[i] += v * ky; } } }
  let mx = 0; for (let i = 0; i < n * n; i++) mx = Math.max(mx, Math.abs(gx[i]), Math.abs(gy[i])); const fx = Float32Array.from(gx), fy = Float32Array.from(gy), out = new Uint8Array(n * n * 4);
  for (let i = 0; i < n * n; i++) { out[i * 4] = (fx[i] / mx) * 127 + 128; out[i * 4 + 1] = (fy[i] / mx) * 127 + 128; out[i * 4 + 2] = 128; out[i * 4 + 3] = 255; }
  return finish(new THREE.DataTexture(out, n, n, THREE.RGBAFormat));
}
function finish(t) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t; }

function lawnNone() { const t = new THREE.DataTexture(new Uint8Array([255, 128, 128, 0]), 1, 1, THREE.RGBAFormat); t.needsUpdate = true; return t; }

// ---------- 着色器公用段 ----------
const PARS = /* glsl */`
uniform float uFillO, uGlow, uLook, uTime, uSkyOff, uHazeD, uHemiK, uOutside, uLit, uInK;
uniform sampler2D uSky, uNoise, uWave, uGrass, uLawn;
uniform vec3 uRoomC, uSkyGain, uHazeA, uHazeB, uSunD, uSunC, uGrassAvg;
float lookCabin(vec3 p, float up) { // 园子里三间小屋的里头：泳池小屋、谷仓（人字顶，只算朝下的那面）、车库。1 是在屋里。模型挪了这里要跟着改
  vec3 a = abs(p - vec3(-26.0, 1.2, -63.0)), b = abs(p - vec3(-57.0, 3.4, -91.0)), c = abs(p - vec3(73.0, 1.4, 25.0));
  return max(max(step(a.x, 3.77) * step(a.y, 1.41) * step(a.z, 4.77), step(b.x, 5.86) * step(b.y, 3.62) * step(b.z, 6.42) * max(step(p.y, 3.0), step(up, 0.2))), step(c.x, 12.62) * step(c.y, 1.61) * step(c.z, 10.62));
}
vec3 lookHaze(vec3 d) { float s = max(dot(d, uSunD), 0.0); return uHazeA + uHazeB * (0.45 * s * s + pow(s, 16.0)); }
vec3 lookSky(vec3 d) {
  float el = asin(clamp(d.y, 0.0, 1.0));
  vec2 uv = vec2(fract(atan(d.z, d.x) * 0.15915494 + 0.5 + uSkyOff), 1.0 - (1.5707963 - el) / (3.1415927 * ${ROWS}));
  vec3 y = min(pow(textureLod(uSky, uv, 0.0).rgb, vec3(2.2)), vec3(0.985));
  return y / (1.0 - y) * uSkyGain;
}
vec3 lookSkyFull(vec3 d) { return mix(lookHaze(normalize(vec3(d.x, max(d.y, 0.0), d.z))), lookSky(d), smoothstep(-0.01, 0.075, d.y)); }
`;

const skyVert = 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); gl_Position.z = gl_Position.w * 0.999999; }';
const skyFrag = /* glsl */`varying vec3 vP; uniform float uEnvPass, uDisc, uStars, uRidge; uniform vec3 uAdd, uMtn[12]; ${PARS}
float ridge(float a, float k, float s){ return textureLod(uNoise, vec2(a * k + s, s), 0.0).r * 0.62 + textureLod(uNoise, vec2(a * k * 3.0 + s, s + 0.4), 0.0).b * 0.34; }
float h31(vec3 p){ return fract(sin(dot(p, vec3(12.9898,78.233,45.164))) * 43758.5453); }
void main(){
  vec3 d = normalize(vP); vec3 c = lookSkyFull(d) + uAdd * (1.0 - 0.65 * max(d.y, 0.0)); float s = max(dot(d, uSunD), 0.0);
  if (uEnvPass > 0.5) { // 给反光用的那一份：地平线以下是草地和树的颜色
    vec3 g = vec3(0.085, 0.11, 0.045) * uLit * 1.6; c = d.y < 0.0 ? mix(lookHaze(d) * 0.45, g, smoothstep(0.0, -0.12, d.y)) : c;
    c = min(c, vec3(12.0));
  } else {
    // 三层山（渲染/远景约定.md）：按方向给高度，一层比一层透，山脚更淡；背后透出来的就是天
    float az = fract(atan(d.x, -d.z) * 0.15915494 + 1.0), am = az * 12.0, el = d.y / max(length(d.xz), 1e-3); int ai = int(am) % 12; float af = fract(am); af = af * af * (3.0 - 2.0 * af);
    vec3 H = mix(uMtn[ai], uMtn[(ai + 1) % 12], af); vec3 mc = (vec3(0.085, 0.120, 0.095) * uLit + uSunC * 0.006) * uRidge, hz = lookHaze(normalize(vec3(d.x, 0.02, d.z))) * mix(1.0, 1.35, uRidge) * vec3(0.92, 0.98, 1.0);
    for (int i = 2; i >= 0; i--) {
      float D = i == 0 ? 1500.0 : i == 1 ? 2300.0 : 3500.0, op = i == 0 ? 0.66 : i == 1 ? 0.46 : 0.33, sd = float(i) * 0.31 + 0.13;
      float hh = H[i] * (0.62 + 0.80 * ridge(az, 3.0 + float(i), sd)) + H[i] * 0.045 * (textureLod(uNoise, vec2(az * 23.0, sd), 0.0).a - 0.5), top = (hh - cameraPosition.y) / D, foot = -cameraPosition.y / D;
      vec3 lay = mix(hz, mc * (0.86 + 0.28 * textureLod(uNoise, vec2(az * 31.0, el * 9.0 + sd), 0.0).g), op * mix(0.55, 1.0, smoothstep(foot, max(top, foot + 0.004), el))); // 越远越接近天边的颜色，云不会透到山前面
      c = mix(c, lay, (i == 2 ? 0.90 : 0.95) * smoothstep(top + (i == 2 ? 0.0032 : 0.0014), top - (i == 2 ? 0.0032 : 0.0014), el));
    }
    c += uSunC * uDisc * (smoothstep(0.99990, 0.99996, s) * 14.0 + pow(s, 900.0) * 0.5 + pow(s, 60.0) * 0.045);
    if (uStars > 0.0 && d.y > 0.03) { vec3 q = floor(d * 150.0); float hs = h31(q); vec3 sc = normalize((q + 0.5 + 0.5 * (vec3(hs, h31(q + 1.7), h31(q + 5.1)) - 0.5)) / 150.0); float sz = 0.0006 + 0.0007 * h31(q + 9.0); c += mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.92, 0.8), hs) * step(0.80, h31(q + 3.0)) * smoothstep(sz, 0.0, distance(d, sc)) * (0.25 + 1.6 * pow(h31(q + 7.0), 4.0)) * uStars * smoothstep(0.03, 0.30, d.y); }
  }
  if (uEnvPass < 0.5) c *= 1.0 + (uInK - 1.0) * 1.4; // 人在屋里时，窗外的天亮上去
  gl_FragColor = vec4(c, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// ---------- 按材质名认出是什么 ----------
const RE = {
  grass: /草坪|草地|草皮|草丘|草坡|lawn/i,
  leaf: /leaf|leaves|叶|树冠|foliage|Flowers|hydrangea/i,
  soil: /^(泥土|树皮覆盖土)$/,
  glass: /玻璃|glass/i,
};
const HEDGE = /紫杉|黄杨|花纹层/; // 修剪绿篱：原来的颜色太深，近乎黑
const PLANT = /叶面|绿篱|灌木|黄杨|leaves|leaf/i;
export function kindOf(m, pkg) {
  const n = m.name || '';
  const indoor = /^(shell|furn)_F[12]_/.test(pkg) || (/^(shell|furn)_RF_POOLHOUSE$/.test(pkg) && !/^城堡/.test(n)); // 屋顶的泳池小屋也是一间屋子（外墙、石瓦在外头，不算）
  if (indoor) return /^shell/.test(pkg) && RE.glass.test(n) && (m.transmission > 0 || m.transparent) && !/彩|灯|镜|磨砂/.test(n) ? 'glass' : 'in'; // 窗玻璃要透亮，看得见窗外
  if ((m.userData?.web_role === 'water' || /^FTN_水面_(锦鲤|触摸)池/.test(n)) && !m.transparentWas && !/柱|花|膜|帘|雾|涟漪/.test(n)) return 'water'; // 雾和涟漪是薄薄的半透明片，几十层叠着，套水面的画法会很费，还会画成实心
  if (RE.grass.test(n) && !/干草|稻草/.test(n)) return 'grass';
  if ((m.alphaTest > 0 || m.transparent) && RE.leaf.test(n) && m.map) return 'leaf';
  if (pkg === 'first' && !m.map && /^leaf|^Leaves/i.test(n)) return 'leaf0';
  if (pkg === 'first' && !m.map && RE.soil.test(n)) return 'soil0';
  if (/碎砖/.test(n)) return 'brick';
  if (/泥土|树皮|覆盖土|花土|种植土|soil|mulch/i.test(n)) return 'soil';
  if (RE.glass.test(n) && (m.transmission > 0 || m.transparent || (pkg === 'first' && /^玻璃/.test(n))) && !/彩色|灯/.test(n)) return 'glass';
  return 'out';
}

const HEMI = 'irradiance += getHemisphereLightIrradiance( hemisphereLights[ i ], geometryNormal );';
// 小屋里四面墙来回照，不吃草地返上来的绿光
const CABIN = `irradiance += mix(uHemiK * getHemisphereLightIrradiance( hemisphereLights[ i ], geometryNormal ), uRoomC * (2.4 + 0.6 * dot(geometryNormal, normalize((viewMatrix * vec4(0.45, 0.5, 0.75, 0.0)).xyz))), lkC);`;
// 草坪的颜色：干的、密的、割草条纹；地面和脚边的草叶共用一份，颜色才接得上
const GRASS = (t) => /* glsl */`    vec4 n1 = texture2D(uNoise, gp * 0.0061), n2 = texture2D(uNoise, gp * 0.043 + 0.21);
    vec3 gc = vec3(0.068, 0.103, 0.022);
    gc = mix(gc, vec3(0.140, 0.128, 0.046), smoothstep(0.44, 0.80, n1.r * 0.6 + n2.g * 0.4) * 0.70); // 偏干偏黄的地方
    gc = mix(gc, vec3(0.040, 0.076, 0.016), smoothstep(0.50, 0.84, n1.b * 0.55 + n2.r * 0.45) * 0.60); // 长得密、颜色深的地方
    gc *= ${t} * (0.84 + 0.32 * n2.b);
    // 割草条纹：每块草坪各有各的方向（uLawn 是从正上方照出来、一块一块分好的），淡淡的、深浅不匀
    vec4 ld = texture2D(uLawn, (gp + vec2(131.0, 141.0)) / 262.0); vec2 la = normalize(ld.rg * 2.0 - 1.0 + 1e-4);
    float ss = smoothstep(-0.35, 0.35, sin(dot(gp, la) * 3.14159 / 1.9 + ld.b * 40.0 + (n1.g - 0.5) * 1.6)) * 2.0 - 1.0;
    vec2 gv = normalize(vFogWorld.xz - cameraPosition.xz + 1e-4);
    gc *= 1.0 + (ld.b - 0.5) * 0.20;
    gc *= 1.0 + ld.a * ss * (0.020 + 0.055 * abs(dot(gv, vec2(-la.y, la.x)))) * (0.35 + 1.2 * n2.r) * exp(-gL * 0.0025);`;
const FRAG = {
  blade: /* glsl */`
  if (uLook > 0.5) { vec2 gp = vFogWorld.xz; float gL = distance(cameraPosition, vFogWorld);
    ${GRASS('vec3(1.0)')}
    diffuseColor.rgb = gc * mix(vec3(0.55), vec3(1.75, 1.65, 1.35), vTip);
  }`,
  grass: /* glsl */`
  if (uLook > 0.5) {
    vec2 gp = vFogWorld.xz; float gL = distance(cameraPosition, vFogWorld);
    vec3 ga = texture2D(uGrass, gp * 0.46).rgb, gb = texture2D(uGrass, mat2(0.8, -0.6, 0.6, 0.8) * gp * 0.11 + 0.37).rgb;
    ga *= ga; gb *= gb;
    float gn = exp(-gL * 0.035);
    vec3 gt = mix(gb / uGrassAvg, ga / uGrassAvg, 0.35 + 0.65 * gn);
    ${GRASS('mix(vec3(1.0), clamp(gt, 0.0, 2.6), 0.85)')}
    diffuseColor.rgb = gc;
  }`,
  leaf: /* glsl */`
  if (uLook > 0.5) {
    #ifdef USE_MAP
      vec2 lt = vMapUv * vec2(textureSize(map, 0)); vec2 dx = dFdx(lt), dy = dFdy(lt);
      diffuseColor.a *= 1.0 + max(0.0, 0.5 * log2(max(dot(dx, dx), dot(dy, dy)))) * 0.28; // 远了叶片不变稀
    #endif
    float ll = dot(diffuseColor.rgb, vec3(0.3, 0.6, 0.1)); vec4 ln = texture2D(uNoise, vFogWorld.xz * 0.031 + vFogWorld.y * 0.02);
    #ifdef LOOK_GREEN
      vec3 lc = mix(vec3(0.020, 0.040, 0.008), vec3(0.165, 0.245, 0.045), clamp(ll * 2.7, 0.0, 1.0)); diffuseColor.rgb = lc * mix(vec3(0.80, 0.95, 0.75), vec3(1.18, 1.05, 0.90), ln.r);
    #endif
  }`,
  leaf0: /* glsl */`
  if (uLook > 0.5) {
    vec3 q = vFogWorld; float a = texture2D(uNoise, q.xz * 0.31 + q.y * 0.23).a * 0.6 + texture2D(uNoise, q.zy * 0.17 + q.x * 0.11).a * 0.6;
    if (a < 0.56) discard; diffuseColor.rgb = mix(vec3(0.030, 0.062, 0.014), vec3(0.075, 0.115, 0.028), a);
  }`,
  soil0: /* glsl */`
  if (uLook > 0.5) {
    vec4 a = texture2D(uNoise, vFogWorld.xz * 0.055), b = texture2D(uNoise, vFogWorld.xz * 0.29);
    vec3 fl = mix(vec3(0.42, 0.10, 0.16), vec3(0.45, 0.36, 0.40), step(0.5, a.g)); // 花坛还没下完：先铺一层像花丛的颜色，不露一大片橙土
    diffuseColor.rgb = mix(vec3(0.050, 0.085, 0.022), vec3(0.085, 0.060, 0.038), smoothstep(0.45, 0.65, a.r)); diffuseColor.rgb = mix(diffuseColor.rgb, fl, smoothstep(0.60, 0.72, b.a) * 0.7) * (0.75 + 0.5 * b.b);
  }`,
  soil: /* glsl */`
  if (uLook > 0.5) { float sl = dot(diffuseColor.rgb, vec3(0.3, 0.6, 0.1)); diffuseColor.rgb = mix(vec3(sl), diffuseColor.rgb, 0.45) * vec3(0.62, 0.52, 0.44) * (0.7 + 0.5 * texture2D(uNoise, vFogWorld.xz * 0.19).a); }`,
  brick: /* glsl */`
  if (uLook > 0.5) { float sl = dot(diffuseColor.rgb, vec3(0.3, 0.6, 0.1)); vec4 bn = texture2D(uNoise, vFogWorld.xz * 0.11); diffuseColor.rgb = mix(vec3(sl), diffuseColor.rgb, 0.80) * vec3(0.62, 0.50, 0.46) * (0.78 + 0.28 * bn.r + 0.16 * bn.a); }`,
  out: /* glsl */`
  if (uLook > 0.5) { // 大块石头、路面、木头：叠一层很淡的深浅，不再是一个颜色涂到底
    vec2 op = abs(vFogWorld.y) < 0.6 ? vFogWorld.xz : vec2(vFogWorld.x + vFogWorld.z, vFogWorld.y);
    diffuseColor.rgb *= 0.88 + 0.13 * texture2D(uNoise, op * 0.021).r + 0.09 * texture2D(uNoise, op * 0.17).g;
  }`,
};
// 水面：两层水波、照菲涅耳反光（天空照片直接反在水里）、往下看是水色和池底、太阳的碎光
const WATER = /* glsl */`
  if (uLook > 0.5) {
    vec3 gN = normalize(cross(dFdx(vFogWorld), dFdy(vFogWorld)));
    if (abs(gN.y) > 0.6) {
      vec2 wp = vFogWorld.xz; float wL = distance(cameraPosition, vFogWorld);
      vec2 w1 = texture2D(uWave, wp * 0.21 + uTime * vec2(0.021, 0.013)).rg - 0.5, w2 = texture2D(uWave, mat2(0.6, 0.8, -0.8, 0.6) * wp * 0.083 - uTime * vec2(0.011, 0.016)).rg - 0.5;
      vec2 wg = (w1 * 0.55 + w2 * 0.45) * uWaveK / (1.0 + wL * 0.012);
      vec3 wN = normalize(vec3(-wg.x, 1.0, -wg.y)), wV = normalize(cameraPosition - vFogWorld);
      float wf = 0.02 + 0.98 * pow(1.0 - max(dot(wN, wV), 0.0), 5.0);
      wf *= mix(0.50, 1.0, smoothstep(12.0, 70.0, wL));
      vec3 wR = reflect(-wV, wN); wR.y = abs(wR.y) + 0.015;
      vec3 wr = lookSkyFull(normalize(wR)); wr = mix(vec3(0.030, 0.045, 0.018) * uLit * 2.2 + uHazeA * 0.05, wr, smoothstep(0.04, 0.20, wR.y + (texture2D(uNoise, wR.xz * 0.7).r - 0.5) * 0.12)); // 贴着水面看过去是岸边树的倒影
      float wd = texture2D(uNoise, wp * 0.045).r;
      vec3 wb = mix(uWaterA, uWaterB, smoothstep(0.25, 0.8, wd)) * uLit;
      float cau = 1.0 - abs(texture2D(uWave, wp * 0.33 + w2 * 0.35 + uTime * 0.013).r * 2.0 - 1.0); wb *= 1.0 + 0.5 * pow(cau, 9.0);
      vec3 gl = uSunC * pow(max(dot(normalize(reflect(-wV, wN)), uSunD), 0.0), 700.0) * 9.0;
      float wt = 1.0 - exp(-uWaterO / max(wV.y, 0.10)); // 往下看水薄、看得见鱼和池底；越平着看水越厚、反光越强
      if (uWaterC > 0.0) { // 太阳照进浅水，池底一张晃动的亮网；远了就淡掉，不闪
        float c1 = 1.0 - abs(texture2D(uWave, wp * 0.20 + w2 * 0.30 + uTime * vec2(0.017, 0.009)).r * 2.0 - 1.0), c2 = 1.0 - abs(texture2D(uWave, mat2(0.8, 0.6, -0.6, 0.8) * wp * 0.29 - w1 * 0.20 - uTime * vec2(0.012, 0.019)).g * 2.0 - 1.0);
        gl += vec3(0.80, 1.0, 0.94) * uLit * uWaterC * (0.015 + 0.38 * pow(c1 * c2, 5.0)) * (1.0 - wf) * exp(-wL * 0.05);
      }
      float wa = clamp(wt + wf - wt * wf + dot(gl, vec3(0.3)), 0.02, 1.0);
      outgoingLight = (wb * wt * (1.0 - wf) + wr * 0.9 * wf + gl) / wa; diffuseColor.a = wa;
    }
  }`;
const GLASS = (/* glsl */`
  if (uLook > 0.5) {
    vec3 iN = normalize(cross(dFdx(vFogWorld), dFdy(vFogWorld))), iV = normalize(cameraPosition - vFogWorld); if (dot(iN, iV) < 0.0) iN = -iN;
    float jf = 0.05 + 0.95 * pow(1.0 - max(dot(iN, iV), 0.0), 5.0); vec3 iR = reflect(-iV, iN + 0.012 * (texture2D(uNoise, vFogWorld.xz * 0.35 + vFogWorld.y * 0.3).rgb - 0.5));
    vec3 ir = iR.y > 0.0 ? lookSkyFull(iR) : mix(uHazeA * 0.5, vec3(0.06, 0.08, 0.035) * uLit * 1.5, smoothstep(0.0, -0.2, iR.y));
    ir = mix(uRoomC, ir, uOutside); /* 站在屋里，玻璃照出来的是亮堂的屋子，不是蓝天 */ float ia = mix(0.02, max(uGlassO, uGlassK * step(0.3, uGlassO)) * (cameraPosition.y > 10.5 && cameraPosition.y < 24.0 && vFogWorld.y > 10.5 ? 0.1 : 1.0), uOutside); float ik = clamp(jf * mix(1.0, 2.2, uOutside), 0.0, 1.0);
    outgoingLight = mix(vec3(0.012, 0.016, 0.018) * uLit, ir, mix(ik, ik / (ia + ik), clamp(uInK - 1.0, 0.0, 1.0))); /* 白天站在屋里：玻璃只添一点反光，不再像一层灰膜 */ diffuseColor.a = clamp(ia + ik, 0.0, 1.0);
    if (uGlow * uGlowK * uOutside > 0.0) { // 傍晚、夜里：一间一间地亮着灯，有的亮有的暗
      vec3 wc = floor(vec3(vFogWorld.x / 3.1 + 0.37, vFogWorld.y / 4.8, vFogWorld.z / 3.1 + 0.11)); float wr = fract(sin(dot(wc, vec3(12.9898, 78.233, 37.719))) * 43758.5453);
      vec3 gw = mix(vec3(1.0, 0.50, 0.18), vec3(1.0, 0.70, 0.40), fract(wr * 7.0)) * smoothstep(0.28, 0.34, wr) * (0.45 + 0.75 * fract(wr * 13.0)) * (0.65 + 0.5 * fract(vFogWorld.y / 4.8));
      outgoingLight += gw * uGlow * 1.7; diffuseColor.a = max(diffuseColor.a, 0.9 * uGlow * step(0.3, wr));
    }
  }`).replaceAll('uOutside', 'gO').replace('{', '{ float gO = uOutside * (1.0 - max(lookCabin(vFogWorld, 0.0), lookCabin(cameraPosition, 0.0)));'); // 小屋里的玻璃，照出来的是屋子，不是天

// 贴了光影图的面：亮度只听光影图的，实时的太阳、天光、环境漫射、夜灯都不再叠；反光留着，金属照旧
// 两层图（日光 × 甲 + 灯光 × 乙）照 scene.json 的 light_mix；老房间只有一层（太阳和灯混在一张，偏橙偏暗），校白、提亮
const BAKE_PARS = 'uniform float uRefl, uPool, uTwo, uLampIn, uLvl; uniform vec2 uMix, uI; uniform vec3 uOne, uFill; uniform float uOneS, uDark; uniform sampler2D lampMap;\n' + LIFT;
const BAKE_A = /* glsl */`
  if (uLook > 0.5 || uTwo > 0.5) { float pk = uTwo > 0.5 ? 0.0 : uPool; reflectedLight.directDiffuse = mix(vec3(dot(reflectedLight.directDiffuse, vec3(0.3, 0.6, 0.1))), reflectedLight.directDiffuse, 0.8) * pk; reflectedLight.directSpecular *= pk; if (uTwo > 0.5) { sheenSpecularDirect = vec3(0.0); clearcoatSpecularDirect = vec3(0.0); } }`;
const BAKE_B = (room) => /* glsl */`
  #ifdef USE_LIGHTMAP
  if (uLook > 0.5 || uTwo > 0.5) {
    const vec3 LK = vec3(0.3, 0.6, 0.1); float lkWas = dot(irradiance, LK), lkRaw = dot(lightMapTexel.rgb, LK) * uI.x; // 旧画质这里有多亮、光影图原来的数
    if (uTwo > 0.5) irradiance = lightMapTexel.rgb * uI.x * mix(max(uMix.x, 0.15), uMix.x, uLampIn) + texture2D(lampMap, vLightMapUv).rgb * uI.y * uMix.y * uLampIn;
    else { vec3 q = lightMapTexel.rgb * uI.x * uOne; irradiance = mix(vec3(dot(q, vec3(0.3, 0.6, 0.1))), q, uOneS) + uFill; }
    irradiance += uLvl * vec3(1.0, 0.98, 0.95); // 分层从上往下看：家具没下，露出的毛地面在光影图里是黑的，补一层匀亮
    // 光影图有些墙和吊顶烘出来是全黑的：黑的地方补成一面匀亮的墙；别处也不许比旧画质暗。补的是近白的光，不发橙
    // 屋里的包一直补；屋顶的包（大厅抬头看到的格子顶就是它）只在人站在屋里时补，站在外面一点不变
    float lkIn = ${room ? '1.0' : '1.0 - uOutside'};${room ? '' : `
    #if NUM_HEMI_LIGHTS > 0
    lkWas += dot(getHemisphereLightIrradiance(hemisphereLights[0], geometryNormal), LK) * (1.0 - uHemiK);
    #endif`}
    if (uTwo < 0.5) irradiance = mix(irradiance, lookLift(irradiance, lkRaw, lkWas, uDark), lkIn);
    if (uTwo < 0.5) radiance *= mix(min(uRefl * (1.0 + 1.2 * lkIn), 1.0), 1.0, metalnessFactor);
    else { radiance *= mix(uRefl, 1.0, metalnessFactor); radiance *= min(1.0, dot(irradiance, LK) * mix(0.3, 4.0, metalnessFactor) / max(dot(radiance, LK), 1e-4)); clearcoatRadiance *= uRefl; clearcoatRadiance *= min(1.0, dot(irradiance, LK) * 0.3 / max(dot(clearcoatRadiance, LK), 1e-4)); }
  }
  #endif`;
// 人在屋里时，屋子范围里露出来的外墙、屋顶的背面（二楼还没下来时从大厅抬头看得到）：室外的光朝下发绿、朝上发蓝，换成不带颜色的光，石头还是石头的颜色
// 站在室外 uInK 是 1，这段不起作用
const INNER = /* glsl */`#if defined( USE_FOG ) && defined( STANDARD )
  if (uLook > 0.5 && uInK > 1.0) {
    const vec3 LK = vec3(0.3, 0.6, 0.1); vec3 iq = abs(vFogWorld - vec3(0.0, 5.3, -13.5)); float ik = step(iq.x, 27.0) * step(iq.y, 5.3) * step(iq.z, 16.5) * min(uInK - 1.0, 1.0);
    reflectedLight.indirectDiffuse = mix(reflectedLight.indirectDiffuse, diffuseColor.rgb * dot(reflectedLight.indirectDiffuse, LK) / max(dot(diffuseColor.rgb, LK), 1e-3), ik);
    reflectedLight.indirectSpecular = mix(reflectedLight.indirectSpecular, vec3(dot(reflectedLight.indirectSpecular, LK)), ik * (1.0 - metalnessFactor));
  }
#endif`;
const MIX = { day: [1, 0.3], dusk: [0.35, 0.8], night: [0.02, 1] }; // scene.json 没写 light_mix 时用
const REFL = { day: 0.27, dusk: 0.2, night: 0.08 };

export class Look {
  constructor(viewer) {
    this.v = viewer; this.on = false; this.mats = new Map(); this.sky = {}; this.envs = {}; this.time = 'day'; this.t = 0;
    this.small = viewer.tier === 'low' || viewer.tier === 'mobile';
    this.inkOn = !viewer.game?.o.still; // 人在屋里时窗外要不要亮上去；游戏先不开，游戏屋里的光调好了再开
    const V3 = (a = 0, b = 0, c = 0) => ({ value: new THREE.Vector3(a, b, c) });
    this.U = {
      uLook: { value: 0 }, uTime: { value: 0 }, uSkyOff: { value: 0 }, uHazeD: { value: 0.0004 }, uHemiK: { value: 1 }, uOutside: { value: 1 }, uInK: { value: 1 }, uLit: { value: 1 }, uGlow: { value: 0 }, uFillO: { value: 0 }, uGlassK: { value: 0 }, uLawn: { value: lawnNone() },
      uSky: { value: null }, uNoise: { value: noiseTex() }, uWave: { value: waveTex() }, uGrass: { value: null },
      uRoomC: V3(...ROOM.day), uSkyGain: V3(1, 1, 1), uHazeA: V3(), uHazeB: V3(), uSunD: V3(0, 1, 0), uSunC: V3(), uGrassAvg: V3(0.1, 0.12, 0.04),
    };
    接光(this.U); this.B = { uLvl: { value: 0 }, uRefl: { value: 0.27 }, uPool: { value: 0 }, uMix: { value: new THREE.Vector2(1, 0.3) }, uOne: V3(...ONE.day), uFill: V3(...FILL.day), uOneS: { value: 0.5 }, uDark: { value: DARK.day } };
    const sm = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, vertexShader: skyVert, fragmentShader: skyFrag, uniforms: { ...this.U, uEnvPass: { value: 0 }, uDisc: { value: 1 }, uStars: { value: 0 }, uRidge: { value: 1 }, uAdd: { value: new THREE.Vector3() }, uMtn: { value: FAR.ridge.map((h) => new THREE.Vector3(...h)) } } });
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(1500, 48, 24), sm); this.dome.frustumCulled = false; this.dome.visible = false; this.dome.renderOrder = -10; viewer.scene.add(this.dome);
    this.loader = new THREE.TextureLoader();
  }
  tex(url, color) {
    return new Promise((res) => this.loader.load(url, (t) => { t.colorSpace = THREE.NoColorSpace; t.wrapS = THREE.RepeatWrapping; if (!color) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; } else { t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; } res(t); }, undefined, () => res(null)));
  }
  /** 首屏前要到的两张：现在这个时段的天空、草 */
  async start(time) {
    this.far ||= new Far(this, PARS);
    const [, g] = await Promise.all([this.loadSky(time), this.tex(this.small ? grassM : grassD, true)]);
    if (g) {
      this.U.uGrass.value = g;
      const c = document.createElement('canvas'); c.width = c.height = 16; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(g.image, 0, 0, 16, 16);
      const d = x.getImageData(0, 0, 16, 16).data, s = [0, 0, 0]; for (let i = 0; i < d.length; i += 4) for (let k = 0; k < 3; k++) s[k] += (d[i + k] / 255) ** 2 / 256;
      this.U.uGrassAvg.value.set(...s);
    }
  }
  loadSky(time) { return (this.sky[time] ||= this.tex(this.small ? SKY[time].m : SKY[time].d).then((t) => { if (!t) delete this.sky[time]; return t; })); }

  /** 一个包到了：认材质、换做法 */
  patch(g, pkg) {
    if (this.near) this.near.dirty = true; this.lawnAt = performance.now() + 900; // 这一批都到了再分草坪，不每个包分一次
    if (!(this.v.game?.o.still && /^(shell|furn)_F[12]_/.test(pkg))) this.shadowKey = null; // 新到的东西也要有影子
    if (pkg === 'out_far') { this.oldFar = g; g.children.forEach((o) => { o.visible = !(this.on && this.far); }); }
    g.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      for (const m of [].concat(o.material)) if (m && !this.mats.has(m)) this.take(m, kindOf(m, pkg), null, null, pkg);
      if ([].concat(o.material).some((m) => m.userData.look === 'water')) { o.castShadow = false; o.renderOrder = 1; }
    });
    if (this.far) g.traverse((o) => this.far.adopt(o)); // 材质都认完了再换旧树
  }
  /** 照原材质复制出来的（贴光照图那份）也跟着换 */
  adopt(copy, from, bake) { const s = this.mats.get(from); if (s) this.take(copy, s.kind, s.was, bake); }
  /** 一张光影图的数：lm 是清单里那条，lamp 是灯光层贴图的 Promise（没有就 null） */
  bake(lm, tex, lamp, tier) {
    const I = (x) => (tier === 'm' && x.intensity_m) || x.intensity || 12.566;
    const u = { uTwo: { value: lm.lamp ? 1 : 0 }, uLampIn: { value: 0 }, uI: { value: new THREE.Vector2(I(lm), lm.lamp ? I(lm.lamp) : 0) }, lampMap: { value: tex } };
    const at = this.t; lamp?.then((t) => {
      if (!t) return; u.lampMap.value = t; if (this.t === at) { u.uLampIn.value = 1; return; } // 和日光一起到的直接亮；晚到的 0.6 秒慢慢亮起来
      let k = 0, was = performance.now(); const go = () => { const now = performance.now(); k = Math.min(1, k + Math.min(50, now - was) / 600); was = now; u.uLampIn.value = k * k * (3 - 2 * k); if (k < 1) requestAnimationFrame(go); }; go(); // 换贴图会卡一下，一帧最多走 50 毫秒，不然还是一下跳亮
    });
    return u;
  }
  bakeTime(t) {
    const mix = this.v.sceneDef?.light_mix?.[t] || MIX[t];
    this.B.uMix.value.set(...mix); this.B.uRefl.value = REFL[t]; this.B.uPool.value = t === 'night' ? 0.8 : 0; this.B.uOne.value.set(...ONE[t]); this.B.uFill.value.set(...FILL[t]); this.B.uOneS.value = t === 'day' ? 0.4 : t === 'dusk' ? 0.55 : 0.62; this.B.uDark.value = DARK[t]; this.U.uRoomC.value.set(...ROOM[t]);
  }
  take(m, kind, was, bake, pkg) {
    const s = { kind, was: was || { transmission: m.transmission, transparent: m.transparent, opacity: m.opacity, depthWrite: m.depthWrite, side: m.side, alphaToCoverage: m.alphaToCoverage, envMap: m.envMap, envMapIntensity: m.envMapIntensity, thickness: m.thickness } };
    m.userData.look = kind; this.mats.set(m, s);
    const U = this.U, extra = {};
    if (kind === 'water') {
      const pool = /泳池|清水|pool/i.test(m.name), koi = /锦鲤池|触摸池/.test(m.name); // 看鱼的两个池子：水色厚一点、水波大一点、池底有晃动的亮纹，一眼是水；喷泉、鱼缸、水盆照旧
      Object.assign(extra, { uWaterA: { value: new THREE.Vector3(...(pool ? [0.10, 0.34, 0.40] : koi ? [0.10, 0.34, 0.32] : [0.075, 0.125, 0.085])) }, uWaterB: { value: new THREE.Vector3(...(pool ? [0.04, 0.20, 0.28] : koi ? [0.05, 0.22, 0.22] : [0.028, 0.062, 0.046])) }, uWaterO: { value: pool ? 0.05 : koi ? 0.15 : 0.055 }, uWaveK: { value: pool ? 0.16 : koi ? 0.36 : 0.11 }, uWaterC: { value: koi ? 1 : 0 } });
    }
    if (kind === 'glass') extra.uGlowK = { value: /^玻璃/.test(m.name) && (pkg === 'facade' || pkg === 'first') ? 1 : 0 };
    if (kind === 'glass') extra.uGlassK = this.U.uGlassK; // 游戏档不画远处房间，窗玻璃就反光多一点、不透出空壳
    if (kind === 'glass') extra.uGlassO = { value: /磨砂|防撞|背漆/.test(m.name) ? 0.7 : pkg === 'facade' || pkg === 'first' ? 0.62 : 0.05 };
    if (kind === 'leaf') { if (/^(leaf|Leaves)/i.test(m.name)) (m.defines ||= {}).LOOK_GREEN = ''; }
    const own = kind === 'in' || kind === 'glass' || !!bake || /^(shell|furn)_/.test(pkg || ''), roof = kind !== 'in' && kind !== 'glass' && own; // 屋子自己的东西不跟着窗外一起变亮；屋顶上的只亮一点
    m.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, U, extra);
      let f = sh.fragmentShader, v = sh.vertexShader;
      if (bake) {
        Object.assign(sh.uniforms, this.B, bake);
        f = f.replace('#include <fog_pars_fragment>', `#include <fog_pars_fragment>\n${BAKE_PARS}`).replace('#include <lights_fragment_begin>', `#include <lights_fragment_begin>\n${BAKE_A}`).replace('#include <lights_fragment_maps>', `#include <lights_fragment_maps>\n${BAKE_B(kind === 'in')}`);
      }
      if (!f.includes('#include <fog_fragment>')) return;
      const W3 = THREE.ShaderChunk.fog_pars_vertex.includes('vFogWorld') ? '' : '#ifdef USE_FOG\nvarying vec3 vFogWorld;\n#endif'; // 看房那边已经写进公用段；游戏单独打开时没有，这里补
      v = v.replace('#include <fog_pars_vertex>', `#include <fog_pars_vertex>\n${W3}`).replace('#include <fog_vertex>', '#ifdef USE_FOG\n vFogDepth = - mvPosition.z;\n vFogWorld = transpose( mat3( viewMatrix ) ) * ( mvPosition.xyz - viewMatrix[ 3 ].xyz );\n#endif');
      f = f.replace('#include <fog_pars_fragment>', `#include <fog_pars_fragment>\n${W3}\n${PARS}\n${Object.keys(extra).map((k) => `uniform ${extra[k].value.isVector3 ? 'vec3' : 'float'} ${k};`).join('\n')}`);
      if (FRAG[kind]) f = f.replace('#include <alphamap_fragment>', `${FRAG[kind]}\n#include <alphamap_fragment>`);
      if (HEDGE.test(m.name)) f = f.replace('#include <alphamap_fragment>', ' if (uLook > 0.5) diffuseColor.rgb = diffuseColor.rgb * vec3(1.50, 1.42, 1.30) + vec3(0.006, 0.010, 0.002);\n#include <alphamap_fragment>');
      if (kind !== 'in') f = f.replace('#include <lights_fragment_begin>', THREE.ShaderChunk.lights_fragment_begin.replace(HEMI, /^(out|soil|brick)$/.test(kind) ? CABIN : HEMI.replace('irradiance += ', 'irradiance += uHemiK * ')));
      const cabin = /^(out|soil|brick)$/.test(kind) && f.includes(CABIN); // 小屋里：天和草地的反光也不进来
      if (cabin) f = f.replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n float lkC = lookCabin(vFogWorld, inverseTransformDirection(normal, viewMatrix).y);').replace('#include <lights_fragment_maps>', '#ifdef RE_IndirectDiffuse\n vec3 lkI = irradiance;\n#endif\n#include <lights_fragment_maps>\n#ifdef RE_IndirectDiffuse\n irradiance = mix(irradiance, lkI, lkC);\n#endif\n#ifdef RE_IndirectSpecular\n radiance *= 1.0 - 0.6 * lkC;\n#endif');
      if (kind === 'blade') f = f.replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n normal = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);');
      if (kind === 'leaf' || kind === 'leaf0') {
        f = f.replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n if (uLook > 0.5) normal = normalize(mix(normal, normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz), 0.6));')
          .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n if (uLook > 0.5) reflectedLight.directDiffuse += diffuseColor.rgb * vec3(1.15, 1.2, 0.55) * uSunC * pow(max(dot(normalize(vFogWorld - cameraPosition), uSunD), 0.0), 2.0) * 0.16;');
      }
      if (!own) f = f.replace('#include <aomap_fragment>', `#include <aomap_fragment>\n${INNER}`);
      if (kind !== 'in' && kind !== 'water' && kind !== 'glass' && f.includes('#include <lights_fragment_begin>')) { // 影子里有整片蓝天照着，不是黑的；叶子一层层互相透光，再亮一点
        const K = /^leaf/.test(kind) || PLANT.test(m.name) ? '1.7' : '1.0';
        f = f.replace('#include <aomap_fragment>', `#include <aomap_fragment>\n if (uLook > 0.5) reflectedLight.indirectDiffuse += diffuseColor.rgb * mix(uHazeA, vec3(dot(uHazeA, vec3(0.333))), 0.55) * uFillO * ${K}${cabin ? ' * (1.0 - lkC)' : ''} * (0.7 + 0.3 * inverseTransformDirection(normal, viewMatrix).y);`);
      }
      if (kind === 'leaf') f = f.replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n if (uLook > 0.5) { material.specularColor *= 0.45; material.specularColorBlended *= 0.45; }');
      if (kind === 'in') f = f.replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\n if (uLook > 0.5 && metalnessFactor < 0.5) roughnessFactor = max(roughnessFactor, 0.3 * smoothstep(0.0, 0.12, roughnessFactor));');
      if (kind === 'grass') f = f.replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n if (uLook > 0.5) roughnessFactor = 1.0;');
      if (kind === 'water' || kind === 'glass') f = f.replace('#include <opaque_fragment>', `${kind === 'water' ? WATER : GLASS}\n#include <opaque_fragment>`);
      f = f.replace('#include <tonemapping_fragment>', `#ifdef USE_FOG
  if (uLook > 0.5) { vec3 hd = vFogWorld - cameraPosition; float hl = length(hd); gl_FragColor.rgb = mix(gl_FragColor.rgb, lookHaze(hd / hl), 1.0 - exp(-pow(hl * uHazeD, 1.25)));${roof ? '\n    float rk = 0.25; vec3 rc = vec3(1.0);\n    #ifdef STANDARD\n    rk += 0.45 * metalnessFactor; rc = mix(rc, vec3(1.10, 0.97, 1.02), metalnessFactor * clamp(uInK - 1.0, 0.0, 1.0));\n    #endif\n    gl_FragColor.rgb *= (1.0 + (uInK - 1.0) * rk) * rc;' : own ? '' : /^leaf/.test(kind) ? ' gl_FragColor.rgb *= 1.0 + (uInK - 1.0) * 1.4;' : ' gl_FragColor.rgb *= uInK;'} }
#endif
#include <tonemapping_fragment>`).replace('#include <fog_fragment>', 'if (uLook < 0.5) {\n#include <fog_fragment>\n}');
      sh.fragmentShader = f; sh.vertexShader = v; if (kind === 'in' && s.was.transmission > 0) 玻璃着色(sh, m.name);
    };
    m.customProgramCacheKey = () => `look-${kind}${(kind === 'in' && s.was.transmission > 0 && 哪路(m.name)) || ''}${bake ? '-lm' : ''}${roof ? '-r' : own ? '-o' : ''}${PLANT.test(m.name) ? '-p' : ''}${HEDGE.test(m.name) ? '-h' : ''}`;
    for (const k of ['map', 'normalMap', 'roughnessMap']) if (m[k] && m[k].anisotropy < 8) m[k].anisotropy = 8;
    this.set(m, s, this.on); m.needsUpdate = true;
  }
  set(m, s, on) {
    const w = s.was; if (s.kind === 'water') { m.polygonOffset = on; m.polygonOffsetFactor = 0.5; m.polygonOffsetUnits = 4; } // 睡莲叶子和水面一样高，让叶子在上面
    Object.assign(m, { opacity: w.opacity, transparent: w.transparent, depthWrite: w.depthWrite, side: w.side, alphaToCoverage: w.alphaToCoverage, envMap: w.envMap, envMapIntensity: w.envMapIntensity });
    if (w.transmission !== undefined) m.transmission = w.transmission;
    if (on) {
      if (s.kind === 'water' || s.kind === 'glass') { if (w.transmission !== undefined) m.transmission = 0; m.transparent = true; m.opacity = 1; m.depthWrite = s.kind === 'water'; }
      if (/安全格栅/.test(m.name)) { m.transparent = true; m.opacity = 0.05; m.depthWrite = false; } // 水面下防落水的细网，真的在水里也几乎看不见
      if (s.kind === 'leaf' && m.alphaTest > 0) m.alphaToCoverage = true;
      if (s.kind === 'in' && w.transmission > 0) { m.transmission = 0; m.transparent = true; m.opacity = 0.3; m.depthWrite = false; } // 水晶坠子这类：不用每帧多画一遍全场
      if (m.transmission > 0) { m.transmission = 0; if (!w.transparent) { m.transparent = true; m.opacity = 0.3; m.depthWrite = false; } } // 别的镜透料子（鱼鳍、鱼眼、杯子）也一样：有一件在画面里，全场就要多画一整遍
      if (s.kind === 'in' && /纱/.test(m.name) && w.transparent) m.opacity = w.opacity * 0.45; // 纱帘薄一点，看得清窗外
      if (s.kind === 'in' && !w.envMap) { m.envMap = this.v.roomEnv; m.envMapIntensity = (w.envMapIntensity ?? 1) * this.roomEnvI(); } // 屋里照旧用原来那份室内反光，亮度不动
    } else if (w.transmission > 0) { m.transmission = 0; if (!w.transparent) { m.transparent = true; m.opacity = s.kind === 'water' ? 0.6 : 0.3; m.depthWrite = false; } } // 省电档也不许镜透
    m.forceSinglePass = on && m.transparent && m.side === THREE.DoubleSide; // 半透明的双面件一遍画完，不用每帧正反各认一次材质
    m.needsUpdate = true;
  }
  roomEnvI() { return this.v.timesTable[this.time].env; }

  setOn(on) {
    this.v.renderer.domElement.style.background = on ? '#000' : '';
    this.on = on; this.U.uLook.value = on ? 1 : 0;
    for (const [m, s] of this.mats) this.set(m, s, on);
    if (this.far) { this.far.g.visible = on; this.far.swap(on); }
    this.oldFar?.children.forEach((o) => { o.visible = !(on && this.far); }); // 旧的那块大绿板换成远景；省电档照旧
    this.setTime(this.time);
  }
  /** 换时段：天空图没到之前先留着上一片天空 */
  async setTime(time) {
    this.time = time; const v = this.v, T = v.timesTable[time], S = SKY[time];
    this.bakeTime(time);
    if (!this.on) {
      this.dome.visible = false; v.sky.visible = true; v.scene.environment = v.roomEnv; v.scene.environmentIntensity = T.env;
      return;
    }
    const t = await this.loadSky(time);
    if (v.disposed || this.time !== time || !this.on) return;
    if (!t) { v.sky.visible = true; this.dome.visible = false; return; } // 图下不来就用原来的渐变天空
    const U = this.U, [sx, sz, el] = S.dir, a = Math.hypot(sx, sz);
    U.uSunD.value.set((sx / a) * Math.cos(el * D2R), Math.sin(el * D2R), (-sz / a) * Math.cos(el * D2R));
    U.uSky.value = t; U.uSkyOff.value = S.az / 360 - (Math.atan2(U.uSunD.value.z, U.uSunD.value.x) / (2 * Math.PI) + 0.5);
    U.uSkyGain.value.set(...S.gain); U.uHazeA.value.set(...S.hazeA); U.uHazeB.value.set(...S.hazeB); U.uHazeD.value = S.dens; U.uHemiK.value = S.hemiK; U.uLit.value = S.lit; U.uGlow.value = S.glow; U.uFillO.value = S.fill;
    const c = new THREE.Color(S.sun); U.uSunC.value.set(c.r, c.g, c.b).multiplyScalar(S.sunI);
    const sm = this.dome.material.uniforms; sm.uDisc.value = S.disc; sm.uStars.value = time === 'night' ? 0.9 : 0; sm.uRidge.value = S.ridge ?? 1; sm.uAdd.value.set(...(S.add || [0, 0, 0]));
    v.sun.color.copy(c); v.sun.intensity = S.sunI;
    if (this.far) { this.far.g.visible = true; this.far.U.uAmb.value = S.amb; this.far.shadows(this.U.uSunD.value); }
    this.dome.visible = true; v.sky.visible = false;
    if (!this.envs[time]) {
      const s = new THREE.Scene(); const d = this.dome.clone(); d.visible = true; s.add(d); sm.uEnvPass.value = 1;
      const pm = new THREE.PMREMGenerator(v.renderer); this.envs[time] = pm.fromScene(s, 0, 1, 4000).texture; pm.dispose(); sm.uEnvPass.value = 0;
    }
    v.scene.environment = this.envs[time]; v.scene.environmentIntensity = S.env;
    for (const [m, s] of this.mats) if (s.kind === 'in' && !s.was.envMap) m.envMapIntensity = (s.was.envMapIntensity ?? 1) * this.roomEnvI();
    this.shadowKey = null;
  }

  shadowSize(n) { const sh = this.v.sun.shadow; if (sh.mapSize.x === n) return; sh.mapSize.set(n, n); sh.map?.dispose(); sh.map = null; this.shadowKey = null; }

  /** 每帧：水波走、影子框跟着看的地方走（总览罩住整座庄园，走路时只罩身边，影子才细） */
  update(dt) {
    this.t += dt; this.U.uTime.value = this.t;
    const v = this.v, sh = v.sun.shadow; this.dome.position.copy(v.camera.position);
    v.renderer.shadowMap.autoUpdate = !this.on;
    if (!this.on) { if (this.fit) { this.fit = null; Object.assign(sh.camera, { left: -70, right: 70, top: 70, bottom: -70, near: 1, far: 400 }); sh.camera.updateProjectionMatrix(); } return; }
    const cam = v.camera.position, D = this.U.uSunD.value;
    const walk = v.mode === 'walk' || v.mode === 'coaster' || v.roomView;
    const home = v.mode !== 'overview' && inHouse(cam); // 屋顶算室外；站在屋顶的玻璃亭、钟房、更衣间里算屋里
    const far2 = !this._at || this._at.distanceTo(cam) > 3 || this._mode !== v.mode; (this._at ||= new THREE.Vector3()).copy(cam); this._mode = v.mode; // 一下子跳过去的（换房间、换看法）直接到位；走着进出门就慢慢变
    const go = home ? 0 : 1, U0 = this.U.uOutside; U0.value = far2 ? go : U0.value + Math.max(-dt / 1.6, Math.min(dt / 1.6, go - U0.value)); this.U.uInK.value = this.inkOn ? ink(this.time, U0.value) : 1; this.B.uLvl.value = v.mode === 'level' && !v.roomView ? { day: 1.7, dusk: 1.0, night: 0.5 }[this.time] : 0;
    const ao = v.composer?.passes?.[0]?.configuration; // 屋里光影图已经有墙角的暗，贴地暗影只留一点；总览时半径放大，楼脚树脚才看得出
    if (ao) { const far = v.mode === 'overview' ? Math.min(1, cam.distanceTo(v.controls.getTarget(this._d ||= new THREE.Vector3())) / 160) : 0; const I = home ? 0.7 : 1.9, R = home ? 1.2 : 2.2 + far * 4.8; if (Math.abs(ao.intensity - I) > 0.01) ao.intensity = I; if (Math.abs(ao.aoRadius - R) > 0.05) ao.aoRadius = R; }
    const c = walk ? cam : v.controls.getTarget(this._c ||= new THREE.Vector3());
    (this.near ||= new NearGrass(this)).update(cam);
    if (this.lawnAt && performance.now() > this.lawnAt) { this.lawnAt = 0; this.near.lawns(); }
    if (this.far) { this.far.trees(); this.far.update(v, walk ? 0 : cam.distanceTo(c)); }
    const dist = walk ? 0 : cam.distanceTo(c), half = walk ? 48 : Math.max(55, Math.min(178, dist * 1.05));
    const q = Math.max(4, half / 12), cx = walk ? c.x : half > 150 ? 0 : c.x, cz = walk ? c.z : half > 150 ? -14 : c.z;
    let h2 = Math.ceil(half / q) * q, px = Math.round(cx / q) * q, pz = Math.round(cz / q) * q;
    const key = this.v.game?.o.still ? `game|${this.time}` : `${this.time}|${h2}|${px}|${pz}`; if (this.v.game?.o.still) { h2 = 150; px = 0; pz = -14; } // 游戏档：整座庄园一张影子，跑到哪儿都不重画
    this.n = (this.n || 0) + 1;
    if (key !== this.shadowKey) {
      this.shadowKey = key; this.fit = h2;
      Object.assign(sh.camera, { left: -h2, right: h2, top: h2, bottom: -h2, near: 1, far: 620 }); sh.camera.updateProjectionMatrix();
      sh.normalBias = Math.min(0.16, (h2 / sh.mapSize.x) * 1.5); sh.bias = -0.0003;
      v.renderer.shadowMap.needsUpdate = true; v.game?.unmask();
    }
    v.sun.target.position.set(px, 0, pz); v.sun.position.set(px + D.x * 300, D.y * 300, pz + D.z * 300);
    if (v.tier !== 'mobile' && !v.game?.o.still && this.n % (walk ? 2 : 6) === 0) v.renderer.shadowMap.needsUpdate = true; // 会动的东西影子隔几帧画一次就够
  }
  dispose() { this.far?.dispose(); this.near?.dispose(); for (const p of Object.values(this.sky)) p?.then?.((t) => t?.dispose()); this.U.uGrass.value?.dispose(); this.U.uNoise.value.dispose(); this.U.uWave.value.dispose(); Object.values(this.envs).forEach((t) => t.dispose()); }
}

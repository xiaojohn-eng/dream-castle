// 游戏里的屋子和看房页一样亮：墙补亮、窗外的天和树提亮、小人的光跟着自己站的地方走、进出门慢慢过渡。
// 挂法（游戏.js，放在挂「外景」那一句后面）：
//   import { 屋里亮 } from './屋里亮.js';        this.mods.push(屋里亮(this.params));
// 亮多少的数在 viewer/indoor.js，和看房页同一份。网址加 &lit=0 关掉，方便比对；跑起来以后可用 world.屋里亮.改({ 补: 0.5 }) 试数。
import { Color, Vector2, Vector3 } from 'three';
import { LIFT, DARK, ink, inHouse } from '../viewer/indoor.js';
import { KEY, chain } from './透.js';

const U = {
  uDark: { value: DARK.day }, // 光影图全黑的墙，至少这么亮
  uMore: { value: new Vector3(1, 0.98, 0.94).multiplyScalar(0.8) }, // 看房页的墙还照着一份「亮屋子的反光」，游戏的墙不算反光，用这一点补上
  uHere: { value: 0 }, uFull: { value: 1 }, // 补多少。uHere：屋顶那几间，1 = 镜头在屋里，0 = 在室外；uFull：一楼二楼，一直是 1
  uInK: { value: 1 }, // 窗外亮几倍
  uUp: { value: new Vector3(2.75, 2.68, 2.52) }, uDown: { value: new Vector3(1.55, 1.48, 1.36) }, // 屋里照在小人身上的光：从上面来的、从地上弹起来的
  uFace: { value: new Vector3(1.0, 0.96, 0.9) }, // 屋里从镜头这边来的一点柔光，脸看得清
};
const MIX = { day: [1, 0.3], dusk: [0.38, 0.46], night: [0, 0.5] }; // 日光、灯光各开几成。scene.json 的 light_mix 写了就听它的
U.uMix2 = { value: new Vector2(1, 0.3) };
/** 只有一层老图的间：那张图是白天的，夜里照着画就雪白。按时段乘一个数：白天正好 1，一个点都不变；夜里白的件落在 80 到 130，略暖；傍晚在中间。等这间也有了灯光那一层，就不走这里 */
const OLD = { day: [1, 1, 1], dusk: [0.34, 0.3, 0.255], night: [0.2, 0.17, 0.138] };
U.uOld = { value: new Vector3(1, 1, 1) };
/** 屋里没有光影图的东西（门、玩具、玻璃、小人）跟着这间的灯一起暗：日光几成 × 前一组 + 灯光几成 × 后一组，白天正好是 1。人站在老房间里时，用上面那个「老图」的数 */
const DAYC = [0.7, 0.766, 0.832], LAMPC = [1, 0.78, 0.56], PANE = [0.55, 0.54, 0.52];
U.uTone = { value: new Vector3(1, 1, 1) }; U.uManT = { value: new Vector3(1, 1, 1) }; U.uPane = { value: new Vector3(...PANE) };
/** 屋里的白门没有光影图，夜里站在新屋看，比旁边的墙亮一大截（176 对 112）。门单用一张皮，夜里再乘这个数，落在 125 上下；着色和原来一字不差，只换它听的那个数，所以不多编一种着色。白天、傍晚正好是 1；人站在老屋里也是 1 */
const DOOR = 0.51, 门皮 = new WeakMap(); U.uDoor = { value: new Vector3(1, 1, 1) };
function 白门(o) {
  const m = o.material; if (!o.isMesh || !m.isMeshBasicMaterial || m.transparent || m.lightMap || m.toneMapped === false) return;
  let c = 门皮.get(m); if (!c) { c = m.clone(); const f = c.onBeforeCompile, k = m.customProgramCacheKey; c.onBeforeCompile = (s, r) => { f.call(c, s, r); if (s.uniforms.uTone) s.uniforms.uTone = U.uDoor; }; c.onBeforeCompile.had = f.had; c.customProgramCacheKey = () => k.call(m); 门皮.set(m, c).set(c, c); }
  o.material = c;
}
/** 金属。屋里不算灯，也没有真反光，金的像纸板，钢的死灰一片。照「看过去会弹到哪」画一间屋子的影子：地暗、腰线暗一道、墙亮、顶更亮、两扇窗两道亮光。
 *  金、铜带着自己的颜色，太亮的地方压一压，免得白得像奶油；不锈钢不带色，主要照出屋子有多亮（room），不看它自己那块光影图，塔里暗处的滑梯也亮得起来。很白的（镜子、白铝，m）只有淡淡的明暗，不出黑带。哪块是金属看顶点颜色第四个数（合并.js 写的） */
const SHINE = /* glsl */`vec3 shine(vec3 lit, vec3 base, vec3 n, vec3 p, vec3 room) {
  vec3 v = normalize(cameraPosition - p); n = normalize(n); if (dot(n, v) < 0.0) n = -n; vec3 r = reflect(-v, n);
  float a = max(base.r, max(base.g, base.b)), k = smoothstep(0.18, 0.42, 1.0 - min(base.r, min(base.g, base.b)) / max(a, 0.02)), m = (1.0 - k) * smoothstep(0.80, 0.88, a);
  vec3 gold = lit * pow(max(base, vec3(0.02)), vec3(0.0, 0.2, 0.75)) * 1.25 / (1.0 + 2.0 * dot(lit, vec3(0.2126, 0.7152, 0.0722))) * (0.38 + 0.62 * smoothstep(-0.4, 0.9, r.y) + 0.9 * pow(max(dot(r, normalize(vec3(-0.5, 0.45, 0.6))), 0.0), 9.0) + 0.5 * pow(max(dot(r, normalize(vec3(0.7, 0.2, -0.5))), 0.0), 14.0));
  float q = (r.y + 0.08) / 0.09, w = abs(dot(normalize(r.xz + vec2(1e-4)), vec2(0.8, 0.6))), x = abs(dot(normalize(r.xz + vec2(1e-4)), vec2(-0.6, 0.8)));
  float e = mix(0.40, 0.76, m) + mix(0.50, 0.14, m) * smoothstep(-0.12, 0.12, r.y) - 0.24 * (1.0 - m) * exp(-q * q) + 0.22 * smoothstep(0.4, 0.9, r.y)
    + (1.0 - 0.8 * m) * (0.85 * smoothstep(0.90, 0.98, w) + 0.45 * smoothstep(0.94, 0.99, x)) * smoothstep(0.0, 0.12, r.y) * (1.0 - smoothstep(0.55, 0.75, r.y)) + 0.35 * pow(1.0 - max(dot(n, v), 0.0), 4.0);
  vec3 L = lit / max(base, vec3(0.02));
  vec3 steel = base / max(a, 0.02) * sqrt(a) * mix(L, room, 0.6) * e;
  return mix(steel, gold, k);
}
`;
/** 世界.js 给屋里的料都穿上：金属的亮光；没有光影图的跟着这间的灯暗。发光的灯泡不算；玻璃改它映出来的那点屋里光 */
export function 随灯(q) { if (!q.isMeshBasicMaterial || !q.toneMapped) return;
  chain(q, '随灯', (s) => { if (s.uniforms.uBlRoom) { s.uniforms.uBlRoom = U.uPane; return; } s.uniforms.uTone = U.uTone;
    if (q.transparent) { if (!/水晶|灯|火|光/.test(q.name)) s.fragmentShader = 'uniform vec3 uTone;\n' + s.fragmentShader.replace('#include <opaque_fragment>', '#ifndef USE_LIGHTMAP\n outgoingLight *= uTone;\n#endif\n#include <opaque_fragment>'); return; } // 纱帘这些
    s.vertexShader = '#ifdef USE_COLOR_ALPHA\nvarying vec3 vMN, vMP;\n#endif\n' + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n#ifdef USE_COLOR_ALPHA\n vMP = (modelMatrix * vec4(transformed, 1.0)).xyz; vMN = mat3(modelMatrix) * normal;\n#endif');
    s.fragmentShader = `uniform vec3 uTone;\n#ifdef USE_COLOR_ALPHA\nvarying vec3 vMN, vMP;\n${SHINE}#endif\n` + s.fragmentShader.replace('#include <opaque_fragment>', `#ifndef USE_LIGHTMAP
 outgoingLight *= uTone;
#endif
#ifdef USE_COLOR_ALPHA
 if (vColor.a < 0.9) outgoingLight = shine(outgoingLight, diffuseColor.rgb, vMN, vMP, uTone);
#endif
#include <opaque_fragment>`); }); }
const SUB = 0.9; // 灯光没到时，借日光的几成顶灯光
const WHITE = new Color(1, 0.97, 0.9), WAS = 0.55; // 旧画质里墙上的天光（白天），indoor.js 的 lookLift 要拿它比

/** 亮着的灯泡、灯罩：游戏里直接画成灯的颜色，一块块橙；看房页亮到发白，这里也往白里调 */
const lamp = (m) => { if (m.isMeshBasicMaterial && m.toneMapped === false && !m.userData.灯) { m.userData.灯 = true; m.color.lerp(WHITE, 0.7); } };
/** 贴了光影图的墙、顶、地、家具。roof = 屋顶那几间：站在露台上看不变，人进了玻璃亭才补 */
function wall(m, roof) {
  if (!m.isMeshBasicMaterial) return; lamp(m); if (!m.transparent) lift(m, roof); // 玻璃不提亮：电梯那样好几层叠着，一提就白茫茫一片
  if (m.toneMapped) chain(m, '暗', (s) => { s.uniforms.uOld = U.uOld; s.fragmentShader = 'uniform vec3 uOld;\n' + s.fragmentShader.replace('#include <aomap_fragment>', '#ifdef USE_LIGHTMAP\n { float q = 1.2 * (1.0 - uOld.g); reflectedLight.indirectDiffuse *= uOld * ((1.0 + q) / (1.0 + q * dot(reflectedLight.indirectDiffuse, vec3(0.3, 0.6, 0.1)))); }\n#endif\n#include <aomap_fragment>'); }); // 排在「补」后面、画金属前面。老图里特别亮的地方（塔里的浴室）夜里多压一点；白天 q 是 0，就是乘 1
}
function lift(m, roof) {
  chain(m, '补', (s) => {
    s.uniforms.uDark = U.uDark; s.uniforms.uMore = U.uMore; s.uniforms.uLit = roof ? U.uHere : U.uFull;
    s.fragmentShader = `uniform float uDark, uLit; uniform vec3 uMore;\n${LIFT}\n` + s.fragmentShader.replace('#include <aomap_fragment>', `#ifdef USE_LIGHTMAP
  { float raw = dot(lightMapTexel.rgb, vec3(0.3, 0.6, 0.1)) * lightMapIntensity; vec3 irr = reflectedLight.indirectDiffuse * PI, lit = lookLift(irr, raw, raw + ${WAS.toFixed(2)}, uDark) + uMore;
    reflectedLight.indirectDiffuse = mix(irr, lit, uLit) * RECIPROCAL_PI; }
#endif
#include <aomap_fragment>`);
  });
}

/** 两层光影图的墙、地、家具：亮度 = 日光 × 几成 + 灯光 × 几成，别的都不补（盖过 世界.js 的「亮」，也不走上面的「补」）。
 *  灯光那张晚到一步：没到时借日光那张顶着（uSub），到了用半秒多换过去（uIn），不会先黑一下 */
function two(m, u) {
  if (!m.isMeshBasicMaterial) return door(m, u); lamp(m);
  chain(m, '两层', (s) => { Object.assign(s.uniforms, u);
    s.fragmentShader = 'uniform float uDayI, uLampI, uIn, uSub; uniform vec2 uMix2; uniform sampler2D lampMap;\n' + s.fragmentShader.replace('#include <aomap_fragment>', `#ifdef USE_LIGHTMAP
  { vec3 dl = lightMapTexel.rgb * uDayI, ll = uIn > 0.0 ? texture2D(lampMap, vLightMapUv).rgb * uLampI : vec3(0.0);
    reflectedLight.indirectDiffuse = (dl * uMix2.x + mix(dl * uSub, ll, uIn) * uMix2.y) * RECIPROCAL_PI; }
#endif
#include <aomap_fragment>`); });
}

/** 外墙包里的门朝屋里的那一面（大门、落地门）：料是照太阳的，贴了光影图就只听光影图的，不再照太阳。跟着门转，光不跳；窗外提亮也管不到它 */
function door(m, u) {
  if (!m.isMeshLambertMaterial && !m.isMeshStandardMaterial) return;
  chain(m, '门里', (s) => { Object.assign(s.uniforms, u);
    s.fragmentShader = 'uniform float uDayI, uLampI, uIn, uSub; uniform vec2 uMix2; uniform sampler2D lampMap;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `#ifdef USE_LIGHTMAP
  { vec3 dl = texture2D(lightMap, vLightMapUv).rgb * uDayI, ll = uIn > 0.0 ? texture2D(lampMap, vLightMapUv).rgb * uLampI : vec3(0.0);
    outgoingLight = diffuseColor.rgb * (dl * uMix2.x + mix(dl * uSub, ll, uIn) * uMix2.y) * RECIPROCAL_PI; }
#endif
#include <opaque_fragment>`); });
}

// 一个点在不在屋里，边上慢慢过渡（范围和 indoor.js 的 inHouse 一样）。按每个小人自己站的地方算，所以我在屋里、别人在室外，各有各的光
const WHERE = /* glsl */`float span(float v, float a, float b, float s) { return smoothstep(a - 0.1, a + s, v) * (1.0 - smoothstep(b - s, b + 0.1, v)); }
float indoors(vec3 p) {
  float low = span(p.x, -27.0, 27.0, 1.0) * span(p.z, -30.0, 3.0, 1.4) * (1.0 - smoothstep(10.05, 10.3, p.y));
  float top = max(max(span(p.x, -6.9, 6.9, 0.6) * span(p.z, -18.9, -5.1, 0.6), span(p.x, -4.0, 4.0, 0.5) * span(p.z, -4.7, 0.9, 0.5)), span(p.x, 8.3, 13.7, 0.5) * span(p.z, -10.7, -5.3, 0.5));
  return max(low, top * smoothstep(9.7, 10.0, p.y) * (1.0 - smoothstep(15.5, 16.0, p.y)));
}`;
/** 小人。站在屋里：太阳照不到，用屋里的光；站在室外：照旧，只在我从屋里往外看时跟着窗外一起亮 */
function person(m) {
  if (!m.isMeshStandardMaterial) return;
  chain(m, '人', (s) => {
    for (const k of ['uInK', 'uUp', 'uDown', 'uFace', 'uManT']) s.uniforms[k] = U[k];
    s.vertexShader = 'varying vec3 vMan;\n' + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n vMan = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    s.fragmentShader = `varying vec3 vMan; uniform float uInK; uniform vec3 uUp, uDown, uFace, uManT;\n${WHERE}\n` + s.fragmentShader.replace('#include <opaque_fragment>', `{ vec3 mn = normalize(normal), mu = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz); float mk = 0.5 + 0.5 * dot(mn, normalize(vec3(-0.25, 0.0, 1.0) + 0.35 * mu));
  vec3 room = diffuseColor.rgb * (mix(uDown, uUp, 0.5 + 0.5 * dot(mn, mu)) + uFace * mk * mk) * uManT * RECIPROCAL_PI + totalEmissiveRadiance;
  outgoingLight = mix(outgoingLight * uInK, room, indoors(vMan)); }
#include <opaque_fragment>`);
  });
  m.needsUpdate = true;
}

class Lit {
  constructor(p) { this.p = p; this.on = p.lit !== '0'; }
  init(game) {
    const w = (this.w = game.world); if (!this.on || !w) return; w.屋里亮 = this; this.done = new WeakSet(); this.out = 1; this.t = 9;
    this.灯来 = new Set(); // 灯光那张刚到、正在慢慢亮起来的
    w.look = { bake: (lm, tex, lamp, tier) => { const b = { roof: /^(lm_)?RF_/.test(lm.room || lm.id) }; if (!lm.lamp) return b;
      const I = (x) => (tier === 'm' && x.intensity_m) || x.intensity; b.two = { uDayI: { value: I(lm) }, uLampI: { value: I(lm.lamp) }, uIn: { value: 0 }, uSub: { value: SUB }, uMix2: U.uMix2, lampMap: { value: tex } }; b.皮 = [];
      lamp?.then((t) => { if (!t) return; b.灯 = t; b.two.lampMap.value = t; for (const c of b.皮) c.灯图 = t; this.灯来.add(b.two); }); return b; },
      adopt: (c, m, b) => { if (!b?.two) return wall(c, b?.roof); two(c, b.two); b.皮.push(c); if (b.灯) c.灯图 = b.灯; } }; // packages.js 每贴一张光影图就来叫这两下。灯图 挂在皮上，世界.js 放显存时就认得到它
    for (const [k, m] of Object.entries(w.pk.lmMats)) { // 挂上之前已经贴好的
      const L = w.sceneDef.lightmaps?.find((q) => q.lamp && k.endsWith(`|${q.id}`)), f = L?.lamp.files, t = w.pk.tier; let b = null; if (L) b = (this.先贴 ||= {})[L.id] ||= w.look.bake(L, m.lightMap, Promise.resolve(w.pk.lightmapTex[f?.[t] || f?.m || f?.d]), t); w.look.adopt(m, m, b || { roof: /\|lm_RF_/.test(k) }); m.needsUpdate = true; }
    const lamps = (id, g) => { if (/^(shell|furn)_/.test(id)) g.traverse((o) => { if (/室内门.*扇/.test(o.name)) o.traverse(白门); if (o.isMesh) [].concat(o.material).forEach(lamp); }); }; for (const [id, g] of Object.entries(w.pk.groups)) lamps(id, g); w.hooks.push((id, p, g) => lamps(id, g));
  }
  /** 哪几间的墙有灯光那一层。外墙包里的门也有，可那不算一间：不能因为门有，就把老房间里的东西弄暗 */
  有灯的() { const L = new Set((this.w.sceneDef.lightmaps || []).filter((q) => q.lamp).map((q) => q.id)); return new Set((this.w.sceneDef.packages || []).filter((p) => p.kind === 'shell' && (p.lightmaps || []).some((k) => L.has(k))).map((p) => p.room)); }
  /** 新来的小人、刚换上的人物文件 */
  people() { for (const g of this.w.scene.children) if (g.name === '小人') g.traverse((o) => { if (o.isMesh) for (const m of [].concat(o.material)) if (!this.done.has(m)) { this.done.add(m); person(m); } }); }
  /** 每帧。以镜头在哪为准：镜头还在门外，外墙就不能先亮起来 */
  frame(dt) {
    if (!this.w || !this.on) return; const c = this.w.camera.position, L = this.w.外景?.look, go = inHouse(c) ? 0 : 1;
    const jump = !this.at || this.at.distanceTo(c) > 3; (this.at ||= new Vector3()).copy(c); // 一下子跳过去的直接到位，走着的 1.6 秒过渡完
    this.out = jump ? go : this.out + Math.max(-dt / 1.6, Math.min(dt / 1.6, go - this.out));
    U.uHere.value = 1 - this.out; U.uInK.value = ink(L?.time || 'day', this.out);
    if (L) { L.U.uOutside.value = this.out; if (L.U.uInK) L.U.uInK.value = U.uInK.value; }
    const t = L?.time || 'day', M = this.w.sceneDef.light_mix?.[t] || MIX[t] || MIX.day, V = U.uMix2.value; if (!this.时) { this.时 = t; V.set(M[0], M[1]); } else { const k = 1 - Math.exp(-dt * 4); V.x += (M[0] - V.x) * k; V.y += (M[1] - V.y) * k; } // 换时段，一秒左右过渡完
    const O = U.uOld.value, 老 = OLD[t] || OLD.day, 慢 = this.老过 ? 1 - Math.exp(-dt * 4) : 1; this.老过 = true; ['x', 'y', 'z'].forEach((k, i) => { const d = 老[i] - O[k]; O[k] = Math.abs(d) < 0.002 ? 老[i] : O[k] + d * 慢; }); // 差一点点就直接到位：白天要正好是 1
    const 门 = t === 'night' ? DOOR : 1, 门差 = 门 - (this.门 ??= 门); this.门 = Math.abs(门差) < 0.002 ? 门 : this.门 + 门差 * 慢;
    const 间 = (this.两间 ||= this.有灯的()), here = this.w.inside?.id, 双 = here ? (间.has(here) ? 1 : 0) : 间.size * 2 > (this.w.rooms?.length || 1e9) ? 1 : 0; this.双 = this.双 === undefined || jump ? 双 : this.双 + (双 - this.双) * (1 - Math.exp(-dt * 4)); // 站在有灯光那一层的屋里才跟着暗；屋外看多数
    ['x', 'y', 'z'].forEach((k, i) => { const f = O[k] + (Math.min(1, V.x * DAYC[i] + V.y * LAMPC[i]) - O[k]) * this.双; U.uTone.value[k] = f; U.uDoor.value[k] = f * (1 + (this.门 - 1) * this.双); U.uPane.value[k] = PANE[i] * f; U.uManT.value[k] = 1 + (f - 1) * 0.75; }); // 小人少暗一点，脸看得清
    for (const q of this.灯来) if ((q.uIn.value = Math.min(1, q.uIn.value + dt / 0.6)) >= 1) this.灯来.delete(q);
    KEY.value.set(1, 0.95, 0.88).multiplyScalar(0.22); // 屋里的柔光改在上面按人算，这里只留室外那一点，免得我一进屋，门外的人也跟着亮
    if ((this.t += dt) > 0.25) { this.t = 0; this.people(); }
  }
  /** 只给比对用：真 = 当场换回没有这份东西时的样子（窗外 1 倍、墙不补），假 = 再打开。不用重开页面就能前后比 */
  比对(off) { U.uFull.value = off ? 0 : 1; U.uHere.value = off ? 0 : 1 - this.out; U.uInK.value = off ? 1 : ink(this.w.外景?.look?.time || 'day', this.out); const L = this.w.外景?.look; if (L?.U.uInK) L.U.uInK.value = U.uInK.value; }
  改(o = {}) { if (o.老) OLD[this.w?.外景?.look?.time || 'day'] = o.老; if (o.补 !== undefined) U.uMore.value.set(1, 0.98, 0.94).multiplyScalar(o.补); if (o.脸 !== undefined) U.uFace.value.set(1, 0.96, 0.9).multiplyScalar(o.脸); if (o.黑墙 !== undefined) U.uDark.value = o.黑墙; return { 补: U.uMore.value.x, 脸: U.uFace.value.x, 黑墙: U.uDark.value, 窗外: U.uInK.value, 在外: this.out }; }
  dispose() { if (this.w?.屋里亮 === this) { delete this.w.屋里亮; delete this.w.look; } }
}
export function 屋里亮(params = {}) { return new Lit(params); }

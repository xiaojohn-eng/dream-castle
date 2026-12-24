// 真的人物：八位家人共用一副骨头、一份动作。人物文件放 数据/人物/<英文名>.glb（手机用小的 <英文名>-phone.glb），动作放 数据/人物/motions.glb。
// 哪个人物还没做好，就先借小设计师的（开发时用假人，见 工具/假人表.js）；动作里缺的几个，先用差不多的顶上。文件一放进来自己就换上。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { Avatar, FACES } from './小人.js';
import { S } from './身体.js';
import { rim } from './透.js';
import { fitClip, speedOf, tubeOf, feet } from './换身材.js';
import 人物表 from './数据/先后/人物表.json';

export const PEOPLE = [['designer', '小设计师'], ['sister', '妹妹'], ['dad', '爸爸'], ['mom', '妈妈'], ['waigong', '外公'], ['waipo', '外婆'], ['yeye', '爷爷'], ['nainai', '奶奶']];
const TINT = [0xc98a4b, 0xff8fa8, 0x4f7fb8, 0x9fd08a, 0xb79be0, 0xe8a05a, 0x7d8f9c, 0x7ed0c0]; // 假人披风的颜色，只为分得清谁是谁
const FILES = import.meta.glob('./数据/人物/*.glb', { query: '?url', import: 'default', eager: true }), INFO = import.meta.glob('./数据/人物/char.json', { import: 'default', eager: true }), 先份 = import.meta.glob('./数据/先后/*.glb', { query: '?url', import: 'default', eager: true }), 身材 = import.meta.glob('./数据/先后/身材-*.json', { query: '?url', import: 'default', eager: true }), 新份 = import.meta.glob('./数据/人物/新/*.glb', { query: '?url', import: 'default', eager: true }); // 先后：工具/切动作.mjs、压小份.mjs 出的
const TIER = new URLSearchParams(location.search).get('tier'), SMALL = ['low', 'mid', 'high'].includes(TIER) ? TIER === 'low' : matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1); // 和 游戏.js 的 pickTier 一样分；iPad 接了键盘、触控板会自称 Macintosh，看它有没有触摸屏
const url = (n) => (SMALL && FILES[`./数据/人物/${n}-phone.glb`]) || FILES[`./数据/人物/${n}.glb`], info = { ...INFO['./数据/人物/char.json'], ...人物表 };
/** 新件：同一个人，图从最早原图重做成 AVIF，小一半（工具/瘦身3 出的，放 数据/人物/新/，名字和旧件一样）。旧件一直留着：这台认不得 AVIF、0.3 秒没答上来、哪张图读坏了，都用旧件 */
const 新址 = (n) => 新份[`./数据/人物/新/${n}${SMALL && FILES[`./数据/人物/${n}-phone.glb`] ? '-phone' : ''}.glb`];
/** 一开页就拿一张 8×8 的橘色小图试解，两条路都要走通（三维库按浏览器挑一条），颜色也要对 */
const 认新图 = (async () => {
  const b = new Blob([Uint8Array.from(atob('AAAAHGZ0eXBhdmlmAAAAAG1pZjFhdmlmbWlhZgAAANZtZXRhAAAAAAAAACFoZGxyAAAAAAAAAABwaWN0AAAAAAAAAAAAAAAAAAAAACJpbG9jAAAAAERAAAEAAQAAAAAA+gABAAAAAAAAACUAAAAjaWluZgAAAAAAAQAAABVpbmZlAgAAAAABAABhdjAxAAAAAA5waXRtAAAAAAABAAAAVmlwcnAAAAA4aXBjbwAAAAxhdjFDgSACAAAAABRpc3BlAAAAAAAAAAgAAAAIAAAAEHBpeGkAAAAAAwgICAAAABZpcG1hAAAAAAAAAAEAAQOBAgMAAAAtbWRhdBIACgg4CL9pAQ0GkDIXFsJjBKAA8oAAAABIWDG4yqi8K4RgXGQ='), (c) => c.charCodeAt(0))], { type: 'image/avif' }), u = URL.createObjectURL(b), c = document.createElement('canvas'), x = c.getContext('2d', { willReadFrequently: true }), 对 = (m) => { x.clearRect(0, 0, 8, 8); x.drawImage(m, 0, 0); const [R, G, B, A] = x.getImageData(4, 4, 1, 1).data; return A > 250 && Math.abs(R - 200) + Math.abs(G - 120) + Math.abs(B - 40) < 40; }; c.width = c.height = 8;
  try { const i = new Image(); await new Promise((ok, no) => { i.onload = ok; i.onerror = no; i.src = u; }); return 对(i) && (typeof createImageBitmap === 'undefined' || 对(await createImageBitmap(b, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }))); } finally { URL.revokeObjectURL(u); }
})().catch(() => false);
/** 这个动作的原点是不是就在座面上。现在的坐、躺、骑、弹琴，座面都比原点高 surfaceY（坐 0.24，躺 0.22），所以答「不是」，位子照旧往下放一点 */
export const hasMotion = (n) => !!(url('motions') && info.motions?.[n] && !info.motions[n].surfaceY);
/** 贴脚用：查脚下地面多高。主页面进游戏时设一句 under.down = (x, y, z, len) => col.down(x, y, z, len)，坡上、台阶上两只脚就各踩各的；不设就照平地走 */
export const under = { down: null };
const SEATED = new Set(['sit', 'lie', 'lie_flat', 'sleep', 'ride', 'play_piano']), STEPS = new Set(['carry_run', 'push', 'walk', 'run']); // 坐躺的；按真速度踩步子的
const cache = new Map(); let ldr = null; const 读 = (u) => (ldr ||= new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)).loadAsync(u);
/** 有新件、又认得，就读新件；图少一张都不算（三维库读不出图不报错，只会给一个没颜色的人），退回旧件 */
const 读人 = async (n, u) => { const v = u === url(n) && 新址(n); if (v && (await Promise.race([认新图, new Promise((r) => setTimeout(r, 300, false))]))) try { const g = await 读(v); if ((await g.parser.getDependencies('texture')).every((t) => t?.image?.width > 0)) return g; throw new Error('有图没读出来'); } catch (e) { console.warn('新的小人没用上，换旧件', n, e); } return 读(u); };
const load = (n, u = url(n)) => { if (!u) return Promise.resolve(null); if (!cache.has(n)) cache.set(n, 读人(n, u).then((g) => { if (n !== 'motions') prep(g); return g; }).catch((e) => { console.warn('人物文件读不了', n, e); return null; })); return cache.get(n); };
/** 先用的那几件：小份的小人、走跑跳一包、别的动作一包、这个人的腿和手臂 */
const 件 = (n) => load(n, 先份[`./数据/先后/${n}.glb`]), 小份 = (n) => (先份[`./数据/先后/${n}-小.glb`] ? `${n}-小` : !url(n) && 先份['./数据/先后/designer-小.glb'] ? 'designer-小' : null), 量过 = {}, 量身 = (n) => { const u = url(n) && 身材[`./数据/先后/身材-${n}.json`]; return u ? (量过[n] ||= fetch(u).then((r) => r.json()).then((q) => { Object.assign(info.rigs[q.rig], { own: q.own || {}, legs: q.legs }); }).catch(() => { for (const r of Object.values(info.rigs)) r.own ||= {}; delete 量过[n]; })) : null; };
const TUBE = /筒|图纸|tube|scroll/i; // 背后的图纸筒单独一块：躺下时它要让到身子右边
/** 做模型时上下唇之间留了 0.08 毫米的缝，后面是嘴里的黑，不到一个像素宽，画出来是一粒一粒的黑点。装上时把下唇那排点挪到上唇上，笑和难过也跟着上唇走；张嘴照旧 */
function 合唇(o) {
  const g = o.geometry, p = g.attributes.position, M = g.morphAttributes.position, D = o.morphTargetDictionary, Y = M?.[D?.mouth_open], 上 = [], 下 = []; if (!Y) return 0; let n = 0;
  for (let i = 0; i < p.count; i++) if (Y.getY(i) < -0.003) 下.push(i); else if (Y.getY(i) > -0.001) 上.push(i);
  for (const i of 下) { let j = -1, d = 0.00015; for (const k of 上) { const e = Math.hypot(p.getX(i) - p.getX(k), p.getY(i) - p.getY(k), p.getZ(i) - p.getZ(k)); if (e < d) { d = e; j = k; } } if (j < 0) continue; n++; for (const a of [p, M[D.smile], M[D.sad]]) if (a) a.setXYZ(i, a.getX(j), a.getY(j), a.getZ(j)); }
  return n;
}
/** 没贴图的几块合成一块（颜色写进顶点），同一张皮的几块也合成一块；带表情键的脸、背后的筒单独留着。一个人只画几次 */
function prep(g) {
  const L = []; g.scene.traverse((o) => { if (o.isSkinnedMesh) L.push(o); }); const by = new Map();
  for (const o of L) { const m = o.material, k = /cape|披风/i.test(m.name) || o.name === 'face' || o.morphTargetInfluences?.length ? null : o.skeleton.uuid + (m.map ? m.uuid : m.roughness < 0.35 ? '亮' : '') + (TUBE.test(o.name) ? '筒' : ''); if (k) (by.get(k) || by.set(k, []).get(k)).push(o); else o.material = skin(m); }
  for (const l of by.values()) { const pic = l[0].material.map ? l[0].material : null; if (pic && l.length < 2) { mark(l[0].geometry, l[0].name); skin(pic); continue; } const gs = l.map((o) => { const s = o.geometry, q = new THREE.BufferGeometry(), n = s.attributes.position.count; for (const k of ['position', 'normal', 'skinIndex', 'skinWeight', ...(pic ? ['uv'] : [])]) { const a = s.attributes[k], F = k === 'skinIndex' ? new Uint16Array(n * 4) : new Float32Array(n * a.itemSize); for (let i = 0; i < n; i++) for (let j = 0; j < a.itemSize; j++) F[i * a.itemSize + j] = a.getComponent(i, j); q.setAttribute(k, new THREE.BufferAttribute(F, a.itemSize)); } if (pic) mark(q, o.name); if (!pic) { const c = new Float32Array(n * 3); for (let i = 0; i < n; i++) o.material.color.toArray(c, i * 3); q.setAttribute('color', new THREE.BufferAttribute(c, 3)); } q.setIndex(s.index ? Array.from(s.index.array) : [...Array(n).keys()]); return q; });
    const a = l[0], m = new THREE.SkinnedMesh(mergeGeometries(gs), skin(pic || new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.62 }))); m.name = TUBE.test(a.name) ? '筒' : '身子'; m.bind(a.skeleton, a.bindMatrix); a.parent.add(m); for (const o of l) o.removeFromParent(); }
  g.scene.traverse((o) => { if (o.isMesh) { 合唇(o); o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false; } });
}
const done = new WeakSet(); // 几块共用一张皮的，边光只加一遍
function skin(m) { if (done.has(m)) return m; done.add(m); m.metalness = 0; if (m.sheen) m.sheen = 0; /* 做模型时布料的绒光写成了纯白，太阳一照整个人像蒙了雾 */ return rim(m, 0.3); }
/** 给披肩（1）、头发（2）的点做个记号，别的是 0：换装.js 靠它只换披肩的颜色、把帽子坐到头发上 */
const partOf = (n) => (/披肩|cape/i.test(n) ? 1 : /发|hair/i.test(n) ? 2 : 0), mark = (g, n) => { g.setAttribute('aPart', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(partOf(n)), 1)); return g; };
const Q = new THREE.Quaternion(), R = new THREE.Quaternion(), E = new THREE.Euler(), T4 = new THREE.Matrix4(), P3 = new THREE.Vector3(), ONE = new THREE.Vector3(1, 1, 1);
const body = (n) => (url(n) ? load(n) : url('designer') ? load('designer') : import.meta.env.DEV ? import('./工具/假人表.js').then((k) => load(`假人${k.default(n)}`, k.default(n))) : Promise.resolve(null));
const FB = { dizzy: 'fall', swim: 'fall', float: 'fall', climb: 'fall', win: 'wave', clap: 'wave', heart: 'wave', dance1: 'laugh', dance2: 'wave', dance3: 'laugh', cry: 'laugh', push: 'carry_idle', eat: 'sit', pet: 'grab', play_piano: 'sit', idle_look: 'idle', map: 'idle_look', lie: 'idle', lie_flat: 'lie', sleep: 'idle' }; // 还没做好的动作，先用谁顶

const EYES = (x) => ({ blink_L: x, blink_R: x }), MUG = { smile: { smile: 0.55 }, happy: { smile: 1, mouth_open: 0.45, brow_up: 0.35 }, surprised: { mouth_o: 1, brow_up: 1 }, dizzy: { blink_L: 0.95, blink_R: 0.1, mouth_o: 0.55, sad: 0.4, brow_up: 0.3 }, sleepy: { ...EYES(1), smile: 0.4 }, cry: { ...EYES(1), sad: 1, mouth_open: 0.45, brow_up: 0.25 }, angry: { ...EYES(0.5), brow_down: 1, sad: 0.35 }, love: { ...EYES(1), smile: 1, mouth_open: 0.25, brow_up: 0.7 } }; // 八种表情用哪几个键、用多少。眼皮半闭是斜的，看着凶，只给 angry 用

export class Person extends Avatar {
  build() { this.model = null; this.ready = false; this.skin = { transparent: false, opacity: 1, color: new THREE.Color(), dispose() {} }; this.b = {}; this.face = 'smile'; }
  setColor(i) { this.color = i % PEOPLE.length; const n = PEOPLE[this.color][0], id = (this.lid = (this.lid || 0) + 1); const on = (g, mo) => { if (!g || id !== this.lid || this.gone) return; const k = this.ready && this.keys, n0 = this.curN, t0 = this.cur?.time || 0; this.dress(g, mo, !url(n) && !url('designer')); if (k && this.keys) for (const q in k.d) this.keys.v[this.keys.d[q]] = k.v[k.d[q]]; if (k && this.clips?.[n0]) this.play(n0, { at: t0, fade: 0 }); /* 小份换细的：同一个动作接着放，脸也接着 */ }, 先 = 件('动作-先'), 全 = () => Promise.all([body(n), 先, 件('动作-后'), 量身(n)]).then(([g, a, b]) => on(g, { animations: [...(a?.animations || []), ...(b?.animations || [])] })), s = 小份(n); if (s) Promise.all([件(s), 先, 量身(n)]).then(([g, a]) => { on(g, a); return 全(); }); else 全(); } // 借小设计师身子的，按小设计师的身高和步子走
  dress(g, mo, dummy) {
    this.model?.removeFromParent(); this.mix?.stopAllAction(); const o = (this.model = cloneSkinned(g.scene)); this.b = {}; this.meshes = []; this.faceMat = null; this.keys = null;
    o.traverse((q) => { if (q.isMesh) { this.meshes.push(q); if (q.morphTargetDictionary?.smile !== undefined) this.keys = { d: q.morphTargetDictionary, v: q.morphTargetInfluences }; if (q.name === 'face' && q.material.map) { q.material = q.material.clone(); q.material.map = q.material.map.clone(); this.faceMat = q.material; } else if (dummy && /cape/i.test(q.material.name)) { q.material = skin(q.material.clone()); q.material.color.setHex(TINT[this.color]); } } else if (q.name) this.b[q.name.replace(/[.:]/g, '')] = q; });
    this.squash.add(o); o.updateMatrixWorld(true); const inv = new THREE.Quaternion(); o.getWorldQuaternion(inv).invert(); this.rest = {}; for (const [k, q] of Object.entries(this.b)) { const w = q.getWorldQuaternion(new THREE.Quaternion()).premultiply(inv); this.rest[k] = { q: q.quaternion.clone(), p: q.position.clone(), w, wi: w.clone().invert(), c: new THREE.Quaternion() }; }
    this.ft = feet(THREE, o); this.tubes = []; const oi = o.matrixWorld.clone().invert(); for (const q of this.meshes) if (q.isSkinnedMesh && TUBE.test(q.name)) { const i = q.skeleton.bones.findIndex((x) => x.name === 'chest'); if (i < 0) continue; const M = oi.clone().multiply(q.skeleton.bones[i].matrixWorld).multiply(q.skeleton.boneInverses[i]); this.tubes.push({ m: q, B: q.bindMatrix.clone(), M, W: M.clone().invert(), k: 0, q: new THREE.Quaternion(), p: new THREE.Vector3() }); }
    const who = PEOPLE[this.color][0], man = Object.values(info.people || {}).find((p) => p.id === who); this.who = who; this.pace = man?.pace || 1; this.tall = url(who) || dummy ? (info.rigs?.[man?.rig]?.height || 1.1) / 1.1 : 1; if (this.tag) this.tag.position.y = 1.1 * this.tall + 0.32; // 高矮照身材表；借别人身子的，就按借来的
    this.clips = null; if (mo?.animations?.length) { this.mix = new THREE.AnimationMixer(o); this.clips = {}; const fits = this.tall === 1 ? 'designer' : who; this.fits = fits; for (const c of mo.animations) { const k = fitClip(c, info, fits), q = k === c ? c.clone() : k; q.tracks = q.tracks.filter((t) => this.b[t.name.slice(0, t.name.lastIndexOf('.'))]); this.clips[c.name] = q; } this.cur = null; } this.ready = true; const f = this.face; this.face = null; this.setFace(f || 'smile');
  }
  /** 表情键慢慢变过去；眨眼要快 */
  mug(dt) { const w = MUG[this.face] || MUG.smile, { d, v } = this.keys, a = 1 - Math.exp(-14 * dt), b = 1 - Math.exp(-45 * dt); for (const k in d) v[d[k]] += ((w[k] || 0) - v[d[k]]) * (k.startsWith('blink') ? b : a); }
  setFace(f) { if (this.face === f) return; this.face = f; if (!this.faceMat) return; const c = info.face?.[f] || info.faces?.[f], i = Math.max(0, FACES.indexOf(f)), n = info.faceGrid || [4, 2]; const [x, y] = Array.isArray(c) ? c : [i % n[0], Math.floor(i / n[0])]; this.faceMat.map.offset.set(x / n[0], y / n[1]); }
  /** 骨头按「人站着时的方向」转：x 前后、y 左右拧、z 侧抬，不用管骨头自己朝哪 */
  turn(k, x, y, z, rate, dt) { const b = this.b[k], r = this.rest?.[k]; if (!b || !r) return; R.setFromEuler(E.set(x, y, z)); Q.copy(r.wi).multiply(R).multiply(r.w); r.c.slerp(Q, 1 - Math.exp(-rate * dt)); b.quaternion.copy(r.q).multiply(r.c); }
  play(n, o = {}) { if (!this.clips[n]) n = this.clips[FB[n]] ? FB[n] : 'idle'; const c = this.clips[n]; if (!c) return; const a = this.mix.clipAction(c); if (this.cur !== a) { a.reset(); a.time = o.at || 0; if (info.motions?.[n]?.loop === false) { a.setLoop(THREE.LoopOnce); a.clampWhenFinished = true; } a.play(); if (this.cur) this.cur.crossFadeTo(a, o.fade ?? 0.13, false); this.cur = a; this.curN = n; } a.timeScale = o.speed ?? (info.motions?.[n]?.loop ? this.pace || 1 : 1); } // 性子：爷爷慢一点，妹妹快一点；只管循环的，走跑看真速度
  kick(k, v = 1) { super.kick(k, v); this.sqv *= 0.35; if (k === 'land' && v > 5) this.landT = 0.16; } // 有手有脚的人，压扁拉长只留一点点
  update(dt, m) {
    super.update(dt, m); this.glide(dt, m); if (!this.ready || !this.clips) return; const sp = Math.hypot(m.vx, m.vz), st = m.st, ref = (n, d) => speedOf(info, n, this.fits) || d, W = ref('walk', 1.4); this.landT = (this.landT || 0) - dt;
    if (!((m.act === 'lie' || m.act === 'sleep') && !this.clips[m.act])) { this.pivot.quaternion.setFromEuler(E.set(st === S.GROUND ? this.lean * 0.35 : 0, 0, this.bank * 0.7)); this.pivot.position.y = 0.5; } // 滚、扑、倒地都由动作来演，身子不整个转
    if (m.act) this.play(m.act, STEPS.has(m.act) ? { speed: sp < 0.25 && m.act === 'push' ? 0 : Math.max(0.35, sp / ref(m.act, 2)) } : SEATED.has(m.act) !== SEATED.has(this.curN) ? { fade: 0.2 } : {}); else if (st === S.GROUND) { if (this.landT > 0 && sp < 1) this.play('land'); else if (sp < 0.25) this.play('idle'); else if (sp < W * 1.75) this.play('walk', { speed: Math.max(0.4, sp / W) }); else this.play('run', { speed: sp / ref('run', 5) }); }
    else if (st === S.AIR) this.play(m.vy > 0.5 ? 'jump_start' : 'fall', { fade: 0.08, at: m.vy > 0.5 ? info.motions?.jump_start?.marks?.['起跳']?.seconds : 0 }); else if (st === S.ROLL) this.play('roll', { speed: Math.max(0.6, sp / ref('roll', 4.7)), fade: 0.07 }); else if (st === S.DIVE || st === S.SLIDE) this.play('dive', { fade: 0.06 }); else if (st === S.TUMBLE) this.play('dizzy', { fade: 0.05 }); else if (st === S.GETUP) this.play('getup', { fade: 0.08, speed: 1.5 }); else if (st === S.SWIM) this.play(sp > 0.5 ? 'swim' : 'float'); else this.play('sit');
    if (this.keys) this.mug(dt); this.ft.undo(); this.mix.update(dt); this.aside(dt); if (this.curN === 'map' && m.act === 'map') { const k = info.motions.map.marks, a = k['看图开始'].seconds, b = k['看图结束'].seconds; if (this.cur.time > b) this.cur.time -= b - a; } // 图纸开着就一直看：这一段头尾一样，来回放
    if (under.down) { const y0 = this.g.position.y; this.ft.step(dt, st === S.GROUND && !SEATED.has(m.act) && this.g.visible, y0, (x, z) => { const L = (this.踩 ||= Array.from({ length: 6 }, () => [1e9, 0, 0, null])); for (const q of L) if (Math.abs(q[0] - x) < 0.003 && Math.abs(q[1] - z) < 0.003 && Math.abs(q[2] - y0) < 0.004) return q[3]; const m = L[(this.踩n = ((this.踩n || 0) + 1) % 6)], q = under.down(x, y0 + 0.5, z, 1); m[0] = x; m[1] = z; m[2] = y0; return (m[3] = q ? q.y : null); }); }
  }
  /** 坐下、站起来时位置是一下子换的：看着从原来那儿滑过去，不闪一下 */
  glide(dt, m) {
    const g = this.g.position, was = this.wasSeat, now = SEATED.has(m.act); this.wasSeat = now; this.off ||= new THREE.Vector3(); this.at ||= g.clone();
    if (was !== undefined && was !== now) { this.off.copy(this.at).sub(g); if (this.off.length() > 1.6) this.off.set(0, 0, 0); } // 太远就是真的换地方，不滑
    this.off.multiplyScalar(Math.exp(-16 * dt)); if (this.off.lengthSq() < 1e-6) this.off.set(0, 0, 0); g.add(this.off); this.at.copy(g);
  }
  /** 躺下时，背后的图纸筒挪到身子右边平放，不压在背下、不戳穿床面；起来再背回去 */
  aside(dt) {
    if (!this.tubes?.length) return; const g = tubeOf(info, this.curN, this.fits);
    for (const t of this.tubes) {
      if (g) { t.q.setFromRotationMatrix(T4.set(g[0][0], g[0][1], g[0][2], 0, g[0][3], g[0][4], g[0][5], 0, g[0][6], g[0][7], g[0][8], 0, 0, 0, 0, 1)); t.p.fromArray(g[1]); } else if (!t.k) continue;
      t.k += ((g ? 1 : 0) - t.k) * (1 - Math.exp(-14 * dt)); if (!g && t.k < 0.004) t.k = 0; T4.compose(P3.copy(t.p).multiplyScalar(t.k), Q.identity().slerp(t.q, t.k), ONE); t.m.bindMatrix.copy(t.W).multiply(T4).multiply(t.M).multiply(t.B);
    }
  }
  limbs(d, dt) {
    if (!this.ready || this.clips) return; const { aL, aR, lL, lR, by, up, w, s, c, act, on, st, m } = d, sit = act === 'sit' || act === 'ride' || act === 'play_piano', T = (k, x, y, z, r = 20) => this.turn(k, x, y, z, r, dt); // 动作文件到之前，先用程序摆
    const kn = (f) => (sit ? 1.45 : st === S.ROLL || st === S.TUMBLE ? 1.9 : st === S.AIR ? 0.9 : on ? Math.max(0, f) * 1.35 * w + 0.05 : 0.2); T('thigh_L', st === S.ROLL ? -1.7 : lL, 0, 0, 26); T('thigh_R', st === S.ROLL ? -1.7 : lR, 0, 0, 26); T('shin_L', kn(c), 0, 0, 26); T('shin_R', kn(-c), 0, 0, 26); T('foot_L', on && w > 0.2 ? lL * 0.3 : 0, 0, 0); T('foot_R', on && w > 0.2 ? lR * 0.3 : 0, 0, 0);
    const z = 0.28, el = on ? 0.25 + 1.1 * w : 0.5; T('upperarm_L', aL[0], aL[1], aL[2] - z); T('upperarm_R', aR[0], aR[1], aR[2] + z); const up2 = act && !sit ? 0.25 : 1; T('lowerarm_L', -el * up2, 0, 0); T('lowerarm_R', -el * up2, 0, 0);
    const cu = st === S.ROLL ? 0.75 : st === S.DIVE || st === S.SLIDE ? -0.2 : 0; T('spine', cu, on ? s * 0.12 * w : 0, 0); T('chest', cu, on ? s * 0.1 * w : 0, 0); T('head', st === S.DIVE || st === S.SLIDE ? -0.7 : st === S.ROLL ? 0.4 : -(this.lean * 0.6), 0, act ? Math.sin((m.actT ?? this.t) * 4) * 0.08 : 0);
    T('cape_1', -Math.min(0.9, d.sp * 0.12) - (st === S.AIR ? Math.max(-0.3, Math.min(0.9, -m.vy * 0.1)) : 0), 0, 0, 8); T('cape_2', -Math.min(0.5, d.sp * 0.07) + Math.sin(this.t * 9) * 0.05 * w, 0, 0, 7); T('tail', Math.sin(this.t * 6) * 0.1, Math.sin(this.t * 5) * 0.25, 0, 9);
    const h = this.b.hips, r = this.rest.hips; if (h && r) h.position.y += (r.p.y + by * 0.7 + (sit ? -0.02 : up && w > 0.2 ? -0.015 : 0) - h.position.y) * Math.min(1, 25 * dt);
  }
  fade(a) { const v = a > 0.12; if (this.squash.visible !== v) this.squash.visible = v; }
  dispose() { this.gone = true; this.mix?.stopAllAction(); this.setName(''); this.g.removeFromParent(); this.shadow.removeFromParent(); this.faceMat?.map?.dispose(); }
}

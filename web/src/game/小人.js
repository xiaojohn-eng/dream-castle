// 小人的骨干：站哪、朝哪、压扁拉长、倾斜、手脚摆多少、该做什么表情。身子和骨头在 人物.js。
import * as THREE from 'three';
import { FEEL } from './手感.js';
import { S } from './身体.js';

export const FACES = ['smile', 'happy', 'surprised', 'dizzy', 'sleepy', 'cry', 'angry', 'love'];
export const ACTS = ['idle', 'idle_look', 'walk', 'run', 'jump_start', 'fall', 'land', 'roll', 'dive', 'getup', 'grab', 'carry_idle', 'carry_run', 'throw', 'push', 'sit', 'lie', 'swim', 'float', 'climb', 'ride', 'wave', 'dance1', 'dance2', 'dance3', 'laugh', 'cry', 'clap', 'heart', 'sleep', 'eat', 'pet', 'play_piano', 'dizzy', 'win', 'lie_flat', 'map', 'hands_up']; // 网上传的是第几个：只能往后加，前面的次序别动
const ACT_FACE = { wave: 'happy', dance1: 'happy', dance2: 'happy', dance3: 'happy', laugh: 'happy', cry: 'cry', clap: 'happy', heart: 'love', sleep: 'sleepy', dizzy: 'dizzy', win: 'happy', lie: 'sleepy', roll: 'surprised', dive: 'surprised', eat: 'happy', pet: 'love', hands_up: 'happy' };

let shared = null;
/** 脚下那团软影子，大家共用一份 */
function parts() {
  if (shared) return shared; const sc = document.createElement('canvas'); sc.width = sc.height = 64; const g = sc.getContext('2d'), q = g.createRadialGradient(32, 32, 4, 32, 32, 32); q.addColorStop(0, 'rgba(0,0,0,.55)'); q.addColorStop(0.6, 'rgba(0,0,0,.3)'); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(0, 0, 64, 64);
  shared = { shadow: new THREE.CircleGeometry(1, 20).rotateX(-Math.PI / 2), shadowMat: new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, fog: false }) }; return shared;
}
const E = new THREE.Euler(), V = new THREE.Vector3(), M4 = new THREE.Matrix4();
// ---------- 坐着也能挥手：下半身照坐，上半身放表情。两段动作拼成一段，拼过一次就留着 ----------
const SITS = new Set(['sit', 'ride', 'play_piano']), LIES = new Set(['lie', 'lie_flat', 'sleep']), LOW = /^(root|hips|thigh|shin|foot|toe|tail)/;
/** 一条轨道放 n 遍，每遍 d 秒，再整个快慢 s 倍 */
const again = (t, n, d, s) => { const N = t.times.length, W = t.values.length / N, T = new Float32Array(N * n), X = new Float32Array(N * n * W); for (let i = 0; i < n; i++) { for (let j = 0; j < N; j++) T[i * N + j] = (t.times[j] + i * d + (i && !j ? 1e-4 : 0)) * s; X.set(t.values, i * N * W); } return new t.constructor(t.name, T, X); };
/** lo 的腿 + up 的上半身。长短不一样：短的多放几遍，腿的快慢再凑一凑，头尾接得上 */
function halves(name, lo, up) {
  const D = up.duration, d = lo.duration, r = Math.max(1, Math.round(d / D)), T = D * r, q = Math.max(1, Math.round(T / d)), s = T / (q * d), had = new Set(), L = [];
  for (const t of up.tracks) if (!LOW.test(t.name)) { had.add(t.name); L.push(again(t, r, D, 1)); } for (const t of lo.tracks) if (!had.has(t.name)) L.push(again(t, q, d, s)); return new THREE.AnimationClip(name, T, L);
}
/** 两只手举过头顶，左右晃：照这副骨头站着时的样子算出来，高矮胖瘦都对。手臂短、头大，直着举手会埋进头发里：先往外斜，再往上，袖子跟着拉长一截 */
function handsUp(av) {
  const R = av.rest, B = av.b, at = (k) => { const v = R[k].p.clone(); for (let o = B[k].parent; o && o !== av.model; o = o.parent) { const r = R[o.name.replace(/[.:]/g, '')]; if (r) v.applyQuaternion(r.q).add(r.p); } return v; }, L = [], T = [0, 0.3, 0.6, 0.9, 1.2], top = av.top || 1;
  for (const k of ['L', 'R']) {
    const u = `upperarm_${k}`, l = `lowerarm_${k}`, h = `hand_${k}`; if (!R[u] || !R[l] || !R[h]) return null; const a = at(u), b = at(l), c = at(h), d0 = b.clone().sub(a).normalize(), d1 = c.clone().sub(b).normalize(), side = Math.sign(a.x) || 1, turn = (n, q) => R[n].q.clone().multiply(R[n].wi.clone().multiply(q).multiply(R[n].w)), U = [], W = [];
    const l0 = b.distanceTo(a) + c.distanceTo(b), f = Math.max(1, Math.min(2.4, ((top - a.y) * 0.95) / l0));
    T.forEach((t, i) => { const w = Math.sin((i / 4) * Math.PI * 2) * 0.1, up = new THREE.Vector3(side * 0.85 + w, 1, 0.12).normalize(), fo = new THREE.Vector3(side * 0.22 + w * 1.6, 1, 0.06).normalize(), q = new THREE.Quaternion().setFromUnitVectors(d0, up); U.push(...turn(u, q).toArray()); W.push(...turn(l, new THREE.Quaternion().setFromUnitVectors(d1, fo.applyQuaternion(q.clone().invert()))).toArray()); });
    L.push(new THREE.QuaternionKeyframeTrack(`${B[u].name}.quaternion`, T, U), new THREE.QuaternionKeyframeTrack(`${B[l].name}.quaternion`, T, W)); for (const n of [l, h]) L.push(new THREE.VectorKeyframeTrack(`${B[n].name}.position`, [0, 1.2], [...R[n].p.clone().multiplyScalar(f).toArray(), ...R[n].p.clone().multiplyScalar(f).toArray()]));
  }
  return new THREE.AnimationClip('hands_up', 1.2, L);
}

export class Avatar {
  constructor(scene, { color = 0, name = '' } = {}) {
    this.g = new THREE.Group(); this.g.name = '小人'; scene.add(this.g); this.pivot = new THREE.Group(); this.g.add(this.pivot); this.squash = new THREE.Group(); this.pivot.add(this.squash);
    this.sq = 1; this.sqv = 0; this.lean = 0; this.bank = 0; this.phase = Math.random() * 6; this.rollA = 0; this.spin = 0; this.t = Math.random() * 9; this.act = 'idle'; this.actT = 0; this.emote = null; this.lastSt = 0; this.lastYaw = 0; this.airPitch = 0; this.alpha = 1; this.blink = 2; this.crouch = 0; this.top = 1.1; this.eye = 0.8; this.sized = null; // 人还没到之前先用这两个数
    this.shadow = new THREE.Mesh(parts().shadow, parts().shadowMat); this.shadow.renderOrder = 1; scene.add(this.shadow);
    if (this.play) { const f = this.play; this.play = (n, o) => f.call(this, this.seated(n), o); } this.build(); this.setColor(color); if (name) this.setName(name);
  }
  /** 坐着时要放哪一段：坐、躺照旧；别的动作只动上半身，人不站起来 */
  seated(n) {
    const b = this.sitAct, C = this.clips; if (!b || !C || !C[b] || SITS.has(n) || LIES.has(n) || n === 'idle') return n; const k = `坐着${b}_${n}`; if (C[k]) return k;
    const up = n === 'hands_up' ? handsUp(this) : C[n]; if (!up) return b; C[k] = halves(k, C[b], up); return k;
  }
  setName(n) {
    this.name = n; if (this.tag) { this.tag.material.map.dispose(); this.tag.material.dispose(); this.tag.removeFromParent(); this.tag = null; } if (!n) return; const c = document.createElement('canvas'); c.width = 256; c.height = 64; const g = c.getContext('2d'); g.font = '600 32px system-ui, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; const w = Math.min(250, g.measureText(n).width + 34); g.fillStyle = 'rgba(40,30,30,.55)'; g.beginPath(); g.roundRect(128 - w / 2, 9, w, 46, 23); g.fill(); g.fillStyle = '#fff'; g.fillText(n, 128, 33, 230);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; this.tag = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, fog: false })); this.tag.scale.set(1.05, 0.26, 1); this.tag.position.y = this.top + 0.32; this.g.add(this.tag);
  }
  /** 头顶多高（top）、眼睛多高（eye）：从骨架的插座 sock_head、sock_face 读；没有插座就量头骨和身子。换人、换身材不用改代码 */
  measure() {
    const o = this.model; this.sized = o; this.rolls = []; this.rollOff = false; o.traverse((q) => { if (/scroll|blueprint|蓝图/i.test(q.name)) this.rolls.push(q); }); /* 背后皮筒里那卷蓝图：单独一件、名字里有 scroll、blueprint 或「蓝图」就认得 */ this.squash.updateWorldMatrix(true, true); const y = (n) => { let r = null; o.traverse((q) => { if (r === null && q.name === n) r = V.setFromMatrixPosition(M4.copy(this.squash.matrixWorld).invert().multiply(q.matrixWorld)).y; }); return r; };
    let top = y('sock_head'), eye = y('sock_face'); if (!(top > 0.5)) { const b = new THREE.Box3().setFromObject(o, true); top = V.copy(b.max).applyMatrix4(M4.copy(this.squash.matrixWorld).invert()).y; } if (!(eye > 0.3)) { const h = y('head'); eye = h > 0.3 ? h + (top - h) * 0.35 : top * 0.75; }
    this.top = top; this.eye = eye; if (this.tag) this.tag.position.y = top + 0.32;
  }
  kick(k, v = 1) { // 来自身体的事件：落地压扁、起跳拉长、撞墙压扁
    const F = FEEL; if (k === 'land') this.sqv -= Math.min(9, v * F.landSquash * 9); else if (k === 'jump') { this.sq = 0.86; this.sqv = 5.2; } else if (k === 'boing') { this.sq = 0.7; this.sqv = 7; } else if (k === 'wall') { this.sqv += 3; this.wallT = 0.16; } else if (k === 'dive') this.sqv += 3; else if (k === 'bonk') { this.sqv -= 5; this.spin = 0; }
  }
  /** m: {x,y,z,yaw,vx,vy,vz,st,t(进入这个状态多久),act(道具或表情指定的动作),slope} */
  update(dt, m) {
    const F = FEEL; if (this.model && this.model !== this.sized) this.measure(); if (this.rolls?.length) { const out = this.g.children.some((q) => q.name === '手里的图纸' && q.visible); if (out !== this.rollOff) { this.rollOff = out; for (const q of this.rolls) q.visible = !out; } } /* 图纸拿在手里，背上那卷就藏起来 */ this.t += dt; this.sitAct = m.q && SITS.has(m.sitAct) ? m.sitAct : null; const sp = Math.hypot(m.vx, m.vz), st = m.st; this.g.position.set(m.x, m.y, m.z); if (m.q) this.g.quaternion.copy(m.q); else this.g.rotation.set(0, m.yaw, 0); this.g.scale.setScalar(m.scale || 1);
    // 压扁拉长：一根弹簧；升得快就拉长
    const want = 1 + (st === S.AIR || st === S.DIVE ? Math.max(-0.06, Math.min(F.jumpStretch, Math.abs(m.vy) * 0.018)) : 0); for (let left = Math.min(dt, 0.1); left > 1e-5; left -= 1 / 120) { const h = Math.min(left, 1 / 120); this.sqv += ((want - this.sq) * F.squashSpring - this.sqv * F.squashDamp) * h; this.sq = Math.max(0.52, Math.min(1.42, this.sq + this.sqv * h)); } this.wallT = (this.wallT || 0) - dt; const xz = 1 / Math.sqrt(this.sq); this.squash.scale.set(xz, this.sq, xz * (this.wallT > 0 ? 0.8 : 1));
    const yr = Math.atan2(Math.sin(m.yaw - this.lastYaw), Math.cos(m.yaw - this.lastYaw)) / Math.max(dt, 1e-3); this.lastYaw = m.yaw; const kl = 1 - Math.exp(-F.leanRate * dt);
    this.lean += ((st === S.GROUND || st === S.AIR ? Math.min(F.leanMax, sp * 0.042) : 0) - this.lean) * kl; this.bank += (Math.max(-0.32, Math.min(0.32, -yr * 0.045 * Math.min(1, sp / 4))) - this.bank) * kl;
    if (st !== this.lastSt) { if (st === S.TUMBLE) this.spin = 0; if (st === S.ROLL) this.rollA = 0; this.lastSt = st; }
    let rx = this.lean, py = 0, cy = 0.5, act = m.act || null;
    if (st === S.ROLL) { this.rollA += (Math.max(sp, 3) / 0.47) * dt; rx = this.rollA; } else if (st === S.DIVE) { this.airPitch += (1.35 - this.airPitch) * (1 - Math.exp(-14 * dt)); rx = this.airPitch; } else if (st === S.SLIDE) { this.airPitch = 1.5; rx = 1.5; py = -0.16; }
    else if (st === S.TUMBLE) { this.spin += dt * 13.5 * Math.max(0.25, 1 - m.t * 0.9); rx = -this.spin; } else if (st === S.GETUP) { const k = Math.min(1, m.t / 0.22); this.airPitch *= Math.exp(-16 * dt); rx = this.airPitch + (1 - k) * 0.25; } else if (st === S.SWIM) { rx = 0.35 + Math.min(0.75, sp * 0.3); py = Math.sin(this.t * 2.6) * 0.03; } else this.airPitch *= Math.exp(-14 * dt);
    if (act === 'lie' || act === 'sleep') { rx = -Math.PI / 2 + 0.12; py = -0.12; } this.pivot.position.y = cy + py; this.squash.position.y = -cy; E.set(rx, 0, this.bank + (st === S.GROUND ? Math.sin(this.phase) * 0.055 * Math.min(1, sp / 3) : 0)); this.pivot.quaternion.setFromEuler(E);
    // 手脚
    this.phase += dt * (sp > 0.3 ? 5 + sp * 1.75 : 0); const w = Math.min(1, sp / 4.5), s = Math.sin(this.phase), c = Math.cos(this.phase), on = st === S.GROUND;
    let aL = [0, 0, 0.16], aR = [0, 0, -0.16], lL = 0, lR = 0, up = 0, by = 0;
    if (on) { aL = [-s * 1.1 * w, 0, 0.2 + 0.35 * w]; aR = [s * 1.1 * w, 0, -0.2 - 0.35 * w]; lL = s * 0.95 * w; lR = -s * 0.95 * w; by = Math.abs(c) * 0.055 * w; up = 1; } else if (st === S.AIR) { const f = m.vy < 0 ? 1 : 0.5; aL = [-0.4, 0, 1.5 + 0.6 * f + Math.sin(this.t * 22) * 0.18 * f]; aR = [-0.4, 0, -1.5 - 0.6 * f - Math.sin(this.t * 22) * 0.18 * f]; lL = 0.5; lR = -0.35; }
    else if (st === S.DIVE || st === S.SLIDE) { aL = [-2.9, 0, 0.35]; aR = [-2.9, 0, -0.35]; lL = 0.35 + Math.sin(this.t * 26) * 0.2; lR = 0.35 - Math.sin(this.t * 26) * 0.2; } else if (st === S.SWIM) { aL = [-1.6 + Math.sin(this.t * 7) * 1.1, 0, 0.6]; aR = [-1.6 - Math.sin(this.t * 7) * 1.1, 0, -0.6]; lL = Math.sin(this.t * 11) * 0.6; lR = -lL; } else if (st === S.TUMBLE) { aL = [0, 0, 1.9]; aR = [0, 0, -1.9]; lL = 0.7; lR = -0.7; }
    const T = m.actT ?? this.t, q = Math.sin(T * 8), q2 = Math.sin(T * 4);
    if (act) switch (act) {
      case 'sit': case 'ride': lL = lR = -1.35; aL = act === 'ride' ? [-1.5, 0, 1.1 + q * 0.2] : [-0.5, 0, 0.15]; aR = act === 'ride' ? [-1.5, 0, -1.1 - q * 0.2] : [-0.5, 0, -0.15]; break;
      case 'hands_up': lL = lR = -1.35; aL = [0, 0, 2.8 + q * 0.15]; aR = [0, 0, -2.8 + q * 0.15]; break;
      case 'wave': aR = [0, 0, -2.6 + q * 0.4]; break; case 'clap': aL = [-1.5, 0.5 + q * 0.45, 0]; aR = [-1.5, -0.5 - q * 0.45, 0]; break;
      case 'dance1': aL = [0, 0, 1.5 + q * 0.9]; aR = [0, 0, -1.5 + q * 0.9]; by = Math.abs(q) * 0.09; this.pivot.rotation.z = q * 0.16; break; case 'dance2': aL = [q * 1.6, 0, 0.8]; aR = [-q * 1.6, 0, -0.8]; this.pivot.rotation.y = q2 * 0.7; by = Math.abs(q) * 0.06; break; case 'dance3': aL = [-3 + q * 0.3, 0, 0.5]; aR = [-3 - q * 0.3, 0, -0.5]; this.pivot.rotation.y = T * 5; by = Math.abs(q) * 0.12; break;
      case 'laugh': by = Math.abs(Math.sin(T * 14)) * 0.05; aL = [-0.9, 0, -0.2]; aR = [-0.9, 0, 0.2]; this.pivot.rotation.x = -0.16; break; case 'cry': aL = [-2.2, 0, -0.35 + q * 0.1]; aR = [-2.2, 0, 0.35 - q * 0.1]; this.pivot.rotation.x = 0.15; break; case 'heart': aL = [-0.3, 0, 2.55]; aR = [-0.3, 0, -2.55]; this.pivot.rotation.z = q2 * 0.12; break; case 'win': aL = [0, 0, 2.6 + q * 0.2]; aR = [0, 0, -2.6 - q * 0.2]; by = Math.max(0, q) * 0.16; break;
      case 'dizzy': this.pivot.rotation.z = q2 * 0.22; this.pivot.rotation.x = Math.cos(T * 4) * 0.12; break; case 'carry_idle': case 'carry_run': case 'grab': aL = [-2.7, 0, 0.35]; aR = [-2.7, 0, -0.35]; break; case 'push': aL = [-1.5, 0, 0.1]; aR = [-1.5, 0, -0.1]; break; case 'throw': aL = [-2.7 + Math.min(2, T * 9), 0, 0.3]; aR = [-2.7 + Math.min(2, T * 9), 0, -0.3]; break; case 'pet': aR = [-1.2 + q * 0.25, 0, -0.1]; this.pivot.rotation.x = 0.3; break; case 'eat': aR = [-2.0 + Math.abs(q) * 0.4, 0, 0.5]; break; case 'play_piano': aL = [-1.3 + q * 0.2, 0, 0.1 + q2 * 0.2]; aR = [-1.3 - q * 0.2, 0, -0.1 + q2 * 0.2]; lL = lR = -1.35; break; default:
    }
    if (!act && on && sp < 0.3) { by = Math.sin(this.t * 2.4) * 0.008; aL = [0, 0, 0.18 + Math.sin(this.t * 2.4) * 0.05]; aR = [0, 0, -0.18 - Math.sin(this.t * 2.4) * 0.05]; }
    this.limbs({ aL, aR, lL, lR, by, up, w, s, c, act, on, st, sp, m }, dt);
    this.blink -= dt; if (this.blink < -0.11) this.blink = 1.8 + Math.random() * 3; this.setFace(m.face || (act && ACT_FACE[act]) || (st === S.TUMBLE || (st === S.GETUP && this.face === 'dizzy') ? 'dizzy' : st === S.DIVE || (st === S.AIR && m.vy < -9) ? 'surprised' : st === S.ROLL ? 'happy' : this.blink < 0 ? 'sleepy' : 'smile'));
  }
  ground(y, a) { this.shadow.visible = a > 0.02 && this.g.visible; const k = 0.42 + (1 - a) * 0.25; this.shadow.scale.set(k, 1, k); this.shadow.position.set(this.g.position.x, y + 0.02, this.g.position.z); }
}

// 击掌：两个人面对面，都按「互动」，啪一声，冒一圈星星。事件 6 号（道具互动表 wire.ev）：[对方座次, 1 伸手 | 2 啪, 编号]。
// 同一个家里有直连时，直连和服务器各送一份，谁先到算谁的；编号一样的第二份不理。
// 谁后按谁说「啪」；两个人同一刻按，各自看到对方伸手就响。同一对人 1 秒里只响一次，所以不会响两声。
import * as THREE from 'three';
import { S } from '../身体.js';
export const FIVE = 6, RULE = { NEAR: 1.7, FACE: 0.45, WAIT: 3000, ONCE: 1000, ARM: 420 }; // 离多近、脸朝多正（1 是正对）、伸手等多久、同一对隔多久才能再响、拍完手再停多久（毫秒）
const COL = [0xffd23f, 0xfff3b0, 0xff8fb1, 0x8fd3ff, 0xa8e6a1], N = 14, LIFE = 1;
const pair = (a, b) => (a < b ? a * 8 + b : b * 8 + a);

/** 只管「谁伸了手、响没响」，不碰画面，好单独核 */
export class Clap {
  constructor(send, boom) { this.send = send; this.boom = boom; this.hand = new Map(); this.last = new Map(); this.seen = new Map(); this.n = Math.floor(Math.random() * 255); }
  out(to, k) { this.n = (this.n % 255) + 1; this.send(to, k, this.n); }
  /** 这份收过了吗（每人记最近 12 个编号） */
  dup(from, n) { if (!n) return false; let L = this.seen.get(from); if (!L) this.seen.set(from, (L = [])); if (L.includes(n)) return true; L.push(n); if (L.length > 12) L.shift(); return false; }
  up(a, b, t) { const h = this.hand.get(a); return !!h && h.to === b && t - h.at < RULE.WAIT; }
  /** 这两个人刚拍过吗 */
  just(a, b, t) { return t - (this.last.get(pair(a, b)) ?? -1e9) < RULE.ONCE; }
  /** 我（几号）对着几号按了「互动」 */
  press(me, to, t) { if (this.just(me, to, t)) return; const h = this.hand.get(me); if (h?.to === to && t - h.at < 350) return; if (this.up(to, me, t)) { this.out(to, 2); this.go(me, to, t); } else { this.hand.set(me, { to, at: t }); this.out(to, 1); } }
  /** 收到几号发来的 */
  got(from, to, k, t, n = 0) { if (this.dup(from, n) || from === to || to > 7 || this.just(from, to, t)) return; if (k === 2 || this.up(to, from, t)) this.go(from, to, t); else this.hand.set(from, { to, at: t }); }
  go(a, b, t) { this.hand.delete(a); this.hand.delete(b); if (this.just(a, b, t)) return; this.last.set(pair(a, b), t); this.boom(a, b); }
  drop(s) { this.hand.delete(s); this.seen.delete(s); for (const [k, h] of this.hand) if (h.to === s) this.hand.delete(k); }
  clear() { this.hand.clear(); this.last.clear(); this.seen.clear(); }
}

let tex = null;
function star() { if (tex) return tex; const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); x.translate(32, 33); x.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 12 : 27, a = (i * Math.PI) / 5 - Math.PI / 2; x[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); } x.closePath(); x.lineJoin = 'round'; x.lineWidth = 6; x.strokeStyle = x.fillStyle = '#fff'; x.stroke(); x.fill(); tex = new THREE.CanvasTexture(c); return tex; }
/** 一圈星星：从两人中间、头那么高散开，往下落一点，淡掉。镜头在自己背后，所以画在身子前面，不然全被挡住。只散一次，不闪 */
class Stars {
  constructor(scene, cam) { this.scene = scene; this.cam = cam; this.L = []; }
  one() { const g = new THREE.Group(); g.visible = false; g.userData.s = []; for (let i = 0; i < N; i++) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: star(), color: COL[i % COL.length], transparent: true, depthWrite: false, depthTest: false, fog: false, toneMapped: false })); s.renderOrder = 20; g.add(s); g.userData.s.push(s); } this.scene.add(g); this.L.push(g); return g; }
  /** 先把样子备好，第一下不卡 */
  warm() { if (!this.L.length) this.one(); }
  at(x, y, z) { const g = this.L.find((q) => !q.visible) || (this.L.length < 4 ? this.one() : this.L[0]); g.visible = true; g.position.set(x, y, z); g.userData.t = 0; this.pose(g); }
  pose(g) { g.quaternion.copy(this.cam.quaternion); const t = g.userData.t, k = t / LIFE, out = 1 - (1 - k) ** 3; g.userData.s.forEach((s, i) => { const a = (i / N) * Math.PI * 2, big = i % 2 ? 0.62 : 1; s.position.set(Math.cos(a) * out * 1.25 * big, Math.sin(a) * out * 1.0 * big - k * k * 0.3, Math.sin(a * 2.3) * out * 0.35); s.scale.setScalar((i % 2 ? 0.24 : 0.36) * Math.min(1, t / 0.08 + 0.4) * (1 - k * 0.35)); s.material.opacity = k < 0.55 ? 1 : Math.max(0, (1 - k) / 0.45); s.material.rotation = (i % 2 ? 1 : -1) * k * 1.6; }); }
  frame(dt) { for (const g of this.L) if (g.visible) { g.userData.t += dt; if (g.userData.t >= LIFE) g.visible = false; else this.pose(g); } }
  dispose() { for (const g of this.L) { g.removeFromParent(); for (const s of g.userData.s) s.material.dispose(); } this.L.length = 0; }
}

/** 接在 一起玩.js 里。net 是 Together */
export class Five {
  constructor(net, send) { this.net = net; this.g = net.g; this.log = []; this.stars = new Stars(this.g.world.scene, this.g.world.camera); this.armT = 0; this.near = null; this.clap = new Clap(send, (a, b) => this.boom(a, b)); }
  get me() { return this.net.slot; }
  pos(s) { return s === this.me ? this.g.view || this.g.body : this.net.who.get(s)?.m; }
  tall(s) { return (s === this.me ? this.g.me : this.net.who.get(s)?.av)?.tall || 1; }
  /** 现在能和谁击掌：站着、离得近、互相看着。对方已经伸手的先挑 */
  find() {
    const b = this.g.body, t = performance.now(); if (!this.net.on || !b || b.st !== S.GROUND || this.g.toys?.sit) return null; let best = null, k = 9; const fx = Math.sin(b.yaw), fz = Math.cos(b.yaw);
    for (const [s, o] of this.net.who) { const m = o.m; if (o.off || !o.seen || m.st !== S.GROUND || Math.abs(m.y - b.y) > 0.6) continue; const dx = m.x - b.x, dz = m.z - b.z, d = Math.hypot(dx, dz); if (d > RULE.NEAR || d < 0.05) continue; if ((fx * dx + fz * dz) / d < RULE.FACE || -(Math.sin(m.yaw) * dx + Math.cos(m.yaw) * dz) / d < RULE.FACE) continue; if (this.clap.just(s, this.me, t)) continue; const w = this.clap.up(s, this.me, t), q = d - (w ? 5 : 0); if (q < k) { k = q; best = { s, o, w, dx, dz }; } }
    return best;
  }
  /** 屏幕下面那行字：旁边有东西能玩就先写东西；有人伸着手等你，就写「击掌」 */
  tip(t) { const n = this.near; if (!n || (t && !n.w)) return t; this.stars.warm(); return '击掌'; }
  /** 按了「互动」。归我管就回 true */
  use(busy) { const n = (this.near = this.find()); if (!n || (busy && !n.w)) return false; const b = this.g.body; b.yaw = b.pyaw = Math.atan2(n.dx, n.dz); this.armT = performance.now() + RULE.WAIT; this.arm0 = performance.now(); this.clap.press(this.me, n.s, performance.now()); return true; }
  got(from, u) { const o = this.net.who.get(from); if (o && u.length && !(o.off)) this.clap.got(from, u[0], u[1] || 1, performance.now(), u[2] || 0); }
  boom(a, b) {
    const p = this.pos(a), q = this.pos(b); if (!p || !q) return; const h = 1.05 * Math.min(this.tall(a), this.tall(b)), at = { x: (p.x + q.x) / 2, y: (p.y + q.y) / 2 + h, z: (p.z + q.z) / 2 }; if (a === this.me || b === this.me) this.armT = Math.min(this.armT || Infinity, performance.now() + RULE.ARM);
    this.stars.at(at.x, at.y, at.z); this.g.sound?.snd?.play('拍手', { at, vol: 1.5 }); this.log.push({ a, b, t: Math.round(this.net.clock()) }); if (this.log.length > 50) this.log.shift();
  }
  /** 伸着手等的样子；一走开、一跳就收 */
  view(m) { const t = performance.now(); if (!this.armT || t > this.armT || m.st !== S.GROUND || Math.hypot(m.vx, m.vz) > 0.8 || m.act) { if (this.armT) { this.armT = 0; } return; } m.act = 'push'; m.actT = Math.min(0.2, (t - (this.arm0 || t)) / 1000); }
  frame(dt) { this.near = this.find(); this.stars.frame(dt); }
  drop(s) { this.clap.drop(s); }
  clear() { this.clap.clear(); this.armT = 0; this.near = null; }
  dispose() { this.stars.dispose(); }
}

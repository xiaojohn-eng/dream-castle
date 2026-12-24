// 第一个小游戏「把花园叫醒」：36 样睡着的（日晷、大花钵、花拱、路灯）抽 12＋3×人数 样，碰到就亮、唱一个音，喷泉高一截。全亮了：水底灯一起亮，大家一起上天，落下来跳舞，拍一张合照。
// 没有倒计时，不用按键，一个人也能玩完。每样东西只有一个「谁先碰到、什么时刻」，在服务器那儿；别的全照这个和共用的钟自己算，所以大家看到的一样。
// 接法：放在 playMod() 后面：this.mods.push(wakeMod());
import * as THREE from 'three';
import { S } from './身体.js';
import { TILE } from './玩法.js';
import D from './数据/叫醒.json';

const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), R = Math.random, rr = (a, b) => a + (b - a) * R(), ease = (t) => t * t * (3 - 2 * t);
// 每种：碰到要多近、罩多大的雾（一团团：高、半径）、灯光多高、用哪个琴、从哪个音起
const K = [
  { n: '日晷', r: 1.5, fog: [[0.45, 0.55], [0.95, 0.5]], top: 1.15, inst: '大提琴', lo: 48, c: [1.5, 1.15, 0.45] },
  { n: '大花钵', r: 1.45, fog: [[0.55, 0.65], [1.15, 0.75]], top: 1.5, inst: '竖琴', lo: 60, c: [1.6, 0.6, 0.85] },
  { n: '花拱', r: 1.35, fog: [[1.1, 0.75], [2.2, 0.95], [2.8, 0.85]], top: 2.7, inst: '木琴', lo: 72, c: [1.6, 0.55, 0.75] },
  { n: '路灯', r: 1.3, fog: [[2.75, 0.55], [2.3, 0.45]], top: 2.75, inst: '八音盒', lo: 72, c: [1.7, 1.15, 0.45] },
];
const FIVE = [0, 2, 4, 7, 9], NAP = [0.5, 0.58, 0.74], LULL = 30, BUDDY = 10; // 五个音，怎么配都好听；睡着的雾色；多久没新的就哼歌；一个人站日晷几秒蝴蝶来
const PIC_TOP = (24 * Math.PI) / 180; // 合照上边仰多少：城堡最高处约 18 度，多留一点天
const FTN = [0, 46], TOP = 6.95, LOW = [1, 0, 3, 5, 4, 2, 6, 7]; // 喷泉中心、顶上多高；谁矮谁站前排（妹妹、小设计师、妈妈、外婆、外公、爸爸…）
const T = { lamp: 2.2, stand: 5.2, up: 6.3, down: 6.9, dance: 9.6, pose: 12.4, snap: 13.3, end: 19 }; // 全亮以后几秒做什么

export function wakeMod() { const w = new Wake(); return { init: (g) => w.init(g), dispose: () => w.dispose() }; } // 每帧由 玩法.js 叫，不让底座直接叫
class Wake {
  constructor() { this.kind = 1; this.name = D.name; this.at = D.start; this.min = D.min; this.max = D.max; }
  init(g) { this.g = g; if (!g.play) { console.warn('叫醒花园没接上：玩法.js 要先接'); return; } g.play.add(this); this.things = D.things.map((d, i) => ({ ...d, i, K: K[d.k], ph: (i * 0.381966) % 1 })); }
  get snd() { return this.g.sound?.snd; }
  // ---------- 开局 ----------
  begin(r) {
    this.L = r.shuffle(this.things, 1).slice(0, Math.min(this.things.length, 12 + 3 * r.n)); const f = r.rng(2); this.L.forEach((q) => { const n = Math.floor(f() * 7); q.midi = q.K.lo + FIVE[n % 5] + 12 * Math.floor(n / 5); }); this.lit = new Map(); this.solo = new Map(); this.F = null; this.last = 0; this.surge = 0; this.jet = 0; this.beat = -1; this.done = new Set(); this.shot = false; this.said = new Set(); this.lullAt = 0;
    for (const q of this.L) { const a = r.at(q.i); if (a != null) { this.lit.set(q.i, r.time - 9); this.last = Math.max(this.last, a); } } // 半路进来：已经亮的直接亮着
    if (this.g.sound?.hold) { this.g.sound.hold(true); this.snd?.music?.(null, 1.5); this.quiet = true; } if (r.time < 3) this.g.hud.toast(r.me ? '花园睡着啦，走过去碰一碰，把它们叫醒' : '花园睡着啦，看他们怎么叫醒', 3600);
  }
  late() { return this.F == null; }
  bar(r) { if (this.F != null) return '花园醒啦！'; const n = this.L.length - this.lit.size; return this.hint || (n > 1 ? `还有 ${n} 样在睡觉` : '还有最后一样！'); }
  // ---------- 碰 ----------
  step(r, dt) {
    const me = r.me && !this.g.play.f, b = this.g.view || this.g.body, P = r.people(); let last = 0, all = true; this.hint = '';
    for (const q of this.L) {
      const a = r.at(q.i); if (a != null) { last = Math.max(last, a); if (!this.lit.has(q.i)) this.wake(r, q, false); continue; } all = false; if (this.lit.has(q.i)) { r.first(q.i); continue; } if (!me || r.time < 0) continue;
      const d = Math.hypot(b.x - q.x, b.z - q.z); if (d > q.K.r || Math.abs(b.y - q.y) > 1.7) { if (this.solo.has(q.i)) { const s = this.solo.get(q.i) - dt * 2; if (s > 0) this.solo.set(q.i, s); else this.solo.delete(q.i); } continue; }
      if (q.k) { this.wake(r, q, true); r.first(q.i); continue; } let near = 0; for (const p of P) if (Math.hypot(p.x - q.x, p.z - q.z) < q.K.r + 0.25 && Math.abs(p.y - q.y) < 1.7) near++; if (near > 1) { this.wake(r, q, true); r.first(q.i); continue; }
      const s = (this.solo.get(q.i) || 0) + dt; this.solo.set(q.i, s); this.hint = P.length > 1 ? '再来一个人，一起站！' : '站住别走，蝴蝶来帮忙啦'; if (P.length > 1 && s > 3) this.hint = '再来一个人！不来也行，蝴蝶在路上'; if (s >= BUDDY) { this.wake(r, q, true); r.first(q.i); }
    }
    this.last = last; if (all && this.F == null) { this.F = last; this.lock0 = !!this.g.toys?.sit; this.dots(null); this.hail(r); } if (this.F != null) this.finale(r, r.time - this.F); else this.lull(r); this.sing(r);
  }
  wake(r, q, mine) {
    this.lit.set(q.i, r.time); this.surge = 1; const at = { x: q.x, y: q.y + q.K.top, z: q.z }, B = this.g.play.bits, near = this.dist(q) < 45; this.snd?.note?.(q.K.inst, q.midi, { vel: mine ? 0.95 : 0.8, ...(mine ? {} : { at, far: 60 }), dur: 1.8 }); if (q.k === 3) this.snd?.play?.('开灯', mine ? { vol: 0.6 } : { at, vol: 0.6 }); if (!near) return;
    for (let i = 0; i < 16; i++) { const a = R() * 6.28, o = rr(0.5, 1.8); B.toss(q.k === 3 || q.k === 0 ? TILE.star : R() < 0.75 ? TILE.petal : TILE.leaf, q.x + Math.cos(a) * 0.3, at.y - R() * 0.5, q.z + Math.sin(a) * 0.3, Math.cos(a) * o, rr(0.6, 2.6), Math.sin(a) * o, rr(0.05, 0.11), i % 4 ? q.K.c : [1.7, 1.6, 1.4], rr(1.3, 2.4), { g: 1.5, drag: 1.5, sway: 0.6, flip: q.k % 3 ? rr(2, 5) : 0 }); } this.tune(q);
  }
  tune(q, soft) { this.g.play.bits.toss(R() < 0.5 ? TILE.note : TILE.notes, q.x, q.y + q.K.top + 0.35, q.z, rr(-0.2, 0.2), soft ? 0.6 : 1.1, rr(-0.2, 0.2), soft ? 0.17 : 0.24, soft ? [1.2, 1.3, 1.6] : q.K.c, 1.7, { g: -0.1, drag: 0.6, spin: 0, sway: 0.4 }); }
  dist(q) { const c = this.g.world.camera.position; return Math.hypot(c.x - q.x, c.z - q.z); }
  /** 醒了的轮流轻轻唱，醒得越多越热闹。拍子照共用的钟，大家听到同一首 */
  sing(r) { const n = Math.floor(r.time / 0.46); if (n === this.beat || r.time < 0) return; this.beat = n; const A = this.L.filter((q) => this.lit.has(q.i)); if (A.length < 2 || (this.F != null && r.time - this.F > T.end - 1)) return; const q = A[(n * 7) % A.length], dn = this.F != null && r.time > this.F + T.up; if (n % 2 && A.length < 6 && !dn) return; this.snd?.note?.(q.K.inst, q.midi, { vel: dn ? 0.5 : 0.26, dur: 0.9 }); if (dn && n % 4 === 0) this.snd?.note?.('大提琴', [48, 43, 45, 43][(n >> 2) & 3], { vel: 0.5, dur: 1.4 }); }
  // ---------- 三十秒没人碰到新的：剩下的自己哼歌，图纸上一闪一闪 ----------
  lull(r) {
    const idle = r.time - this.last, on = idle > LULL, left = this.L.filter((q) => !this.lit.has(q.i)); if (!on) { if (this.lullOn) { this.lullOn = false; this.dots(null); } return; } if (!this.lullOn) { this.lullOn = true; this.lullAt = 0; this.g.hud.toast('听，谁在哼歌？打开图纸看一看', 3200); }
    const n = Math.floor((idle - LULL) / 1.5); if (n !== this.hum) { this.hum = n; const q = left[n % left.length]; if (q) { this.snd?.note?.(q.K.inst, q.midi, { vel: 0.6, at: { x: q.x, y: q.y + q.K.top, z: q.z }, far: 60, dur: 1.2 }); this.tune(q, true); } if (n % 6 === 0) { const b = document.querySelector('.m-btn'); b?.classList.remove('wig'); void b?.offsetWidth; b?.classList.add('wig'); } } this.dots(left);
  }
  /** 图纸上的小亮点。图纸没有现成的口子，这里只往它的花园页上叠一层自己的点，不改它的 */
  dots(L) { const box = this.g.map?.way?.d?.box?.[0], pins = document.querySelector('.m-map .m-pins'); if (!L || !box || !pins) { for (const e of this.pin?.values() || []) e.remove(); this.pin = null; return; } const t = performance.now(); if (t - (this.dotT || 0) < 400) return; this.dotT = t; const cv = pins.parentElement.querySelector('canvas'), s = (cv?.clientWidth || 0) / (box[2] - box[0]); this.pin ||= new Map(); for (const [i, e] of this.pin) if (!L.some((q) => q.i === i)) { e.remove(); this.pin.delete(i); } if (!s) return; for (const q of L) { let e = this.pin.get(q.i); if (!e) { e = document.createElement('i'); e.className = 'p-dot'; pins.append(e); this.pin.set(q.i, e); } e.style.left = `${((q.x - box[0]) * s).toFixed(1)}px`; e.style.top = `${((q.z - box[1]) * s).toFixed(1)}px`; } }
  // ---------- 全亮了 ----------
  hail(r) { [60, 64, 67, 72, 76, 79, 84].forEach((m, i) => this.snd?.note?.('竖琴', m, { vel: 0.8, delay: i * 0.09, dur: 2.4 })); this.snd?.play?.('赢啦', { delay: 0.7, vol: 0.8 }); void r; }
  once(k, f) { if (this.done.has(k)) return; this.done.add(k); f(); }
  finale(r, t) {
    const g = this.g, b = g.body, P = g.play, SP = g.splash, lamps = SP?.s?.L || []; if (t > T.end) { r.lock = false; if (P.f?.keep) P.free(); r.finish(); return; } this.lampK = ease(clamp(t / 0.8, 0, 1)) * (1 - ease(clamp((t - T.end + 1.5) / 1.5, 0, 1)));
    const ride = !!g.toys?.sit; if (!r.me || (ride && !r.lock)) return; // 只看的、正坐着车的：不硬拉
    if (t > T.end - 1) { r.lock = false; return; } const me = this.g.net.slot, L = [...lamps].sort((p, q) => q.z - p.z || p.x - q.x), l = L[me % Math.max(1, L.length)];
    if (t > T.lamp) r.lock = true; if (l && t > T.lamp && t < T.stand) this.once('灯', () => r.fly([l.x, l.f ?? 0.05, l.z], Math.atan2(FTN[0] - l.x, FTN[1] - l.z), { sec: 2.6, h: 4, keep: true, done: () => g.cam?.snap?.(b) })); /* 镜头转到背后，脸朝喷泉，不钻进水盘 */
    if (l && t > T.stand && t < T.down) { if (P.f?.there) this.once('放', () => P.free()); if (t > T.up + 0.3 && b.st !== S.HELD && !SP.lift.fly && b.y < 1.5) this.once('顶', () => { const h = Math.min(l.hi, l.lo + 0.4 * (r.who.length - 1)), v = Math.sqrt(2 * 24 * h); SP.lift.go(lamps.indexOf(l)); if (g.toys) g.toys.pc = h; Object.assign(b, { vy: v, ground: false, coy: 0, buf: 0, plat: null, cut: false }); b.set(S.AIR); b.ev('boing', v); }); }
    if (t > T.down && ((b.st === S.AIR && b.vy < 1.2) || t > T.down + 0.8 || !l)) this.once('落', () => { const p = this.place(r, me); r.fly(p, 0, { sec: Math.max(1.6, T.dance - t - 0.1), h: (g.view || b).z < 46 ? 6 : 1.5, done: () => g.cam?.snap?.(b, Math.PI) }); });
    if (t > T.dance && !P.f) { const E = g.toys?.emote; if (t < T.pose) { if (!E && b.st === S.GROUND) g.toys?.play?.('dance1', T.pose - t); } else if (t < T.snap + 1) { if (E?.act !== 'win' && b.st === S.GROUND) g.toys?.play?.('win', T.snap + 1.2 - t); } }
    if (t > T.snap) this.once('拍', () => { if (!P.f && Math.hypot(b.x, b.z - 58) < 6) this.shot = true; });
  }
  /** 拍照站哪：矮的在前排。每台自己排，次序大家一样 */
  place(r, me) { const c = (s) => LOW.indexOf((s === this.g.net.slot ? this.g.net.look?.[0] : this.g.net.who.get(s)?.c) ?? 7), W = r.who.sort((a, b) => c(a) - c(b) || a - b), n = W.length, front = n > 4 ? Math.ceil(n / 2) : n, i = Math.max(0, W.indexOf(me)), back = i >= front, k = back ? i - front : i, m = back ? n - front : front, z = back ? 57.5 : 58.6, x = (k - (m - 1) / 2 + (n > 4 && front * 2 === n ? (back ? 0.25 : -0.25) : 0)) * (back ? 1.12 : 0.96); /* 前后两排错开站，后排从前排的空当里露出来 */ const h = this.g.col.down(x, 1.4, z, 2); return [x, h ? h.y : 0.03, z]; }
  /** 合照：单独画一张大的（先画 2400×1800，再缩到 1600×1200，边就平滑了）。人站在下半边，后面是整座喷泉和城堡塔尖。只在自己手机里，不传出去 */
  photo(r) {
    const g = this.g, w = g.world, c = w.camera, R = w.renderer, keep = [c.position.clone(), c.quaternion.clone(), c.fov, c.aspect, R.getPixelRatio()], size = R.getSize(new THREE.Vector2()), hid = [], n = r.who.length, pw = 1600, ph = 1200, m = 48, foot = 84, big = Math.min(1.5, (R.capabilities?.maxTextureSize || 4096) / pw);
    try {
      const off = (o) => { if (o?.visible) { o.visible = false; hid.push(o); } }; for (const o of g.net.who.values()) off(o.av?.tag); w.scene.traverse((o) => { if (o.name === '小游戏的圈') off(o); }); const mine = g.me?.g, vis = mine?.visible; if (mine) mine.visible = true;
      const far = n > 6 ? 5.7 : n > 2 ? 5.2 : 4.6, eye = 1.9, low = -Math.atan(eye / (far - 0.85)) , top = PIC_TOP; c.position.set(0, eye, 58.6 + far); c.fov = ((top - low) * 180) / Math.PI; c.aspect = pw / ph; c.updateProjectionMatrix(); c.rotation.set((top + low) / 2, 0, 0); c.updateMatrixWorld(); // 镜头就对着北边：上边留到塔尖，下边留到脚前面 0.85 米
      R.setPixelRatio(1); R.setSize(Math.round(pw * big), Math.round(ph * big), false); w.render(); const p = document.createElement('canvas'); p.width = pw + m * 2; p.height = ph + m + foot + 30; const x = p.getContext('2d'); x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high'; x.fillStyle = '#fffaf0'; x.fillRect(0, 0, p.width, p.height); x.drawImage(g.canvas, 0, 0, g.canvas.width, g.canvas.height, m, m, pw, ph); if (mine) mine.visible = vis;
      const day = new Date(), txt = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`, by = ph + m + (foot + 30) / 2 + 2; x.fillStyle = '#6b4a2e'; x.font = '700 60px "k-hei","PingFang SC","Microsoft YaHei",sans-serif'; x.textBaseline = 'middle'; x.fillText(`我们${D.name}啦`, m + 8, by); x.font = '600 40px system-ui,sans-serif'; x.textAlign = 'right'; x.fillText(txt, m + pw - 8, by); p.toBlob((b) => b && this.show(b, txt), 'image/jpeg', 0.92);
    } catch (e) { console.warn('合照没拍成', e); } finally { R.setPixelRatio(keep[4]); R.setSize(size.x, size.y, false); c.position.copy(keep[0]); c.quaternion.copy(keep[1]); c.fov = keep[2]; c.aspect = keep[3]; c.updateProjectionMatrix(); c.updateMatrixWorld(); for (const o of hid) o.visible = true; }
    const f = document.createElement('div'); f.style.cssText = 'position:absolute;inset:0;background:#fff;opacity:.85;transition:opacity .7s;pointer-events:none;z-index:7'; g.hud.hud.append(f); requestAnimationFrame(() => requestAnimationFrame(() => { f.style.opacity = 0; })); setTimeout(() => f.remove(), 900); this.snd?.play?.('按钮'); this.snd?.play?.('叮', { delay: 0.08 });
  }
  show(blob, day) { this.hide(); const u = (this.url = URL.createObjectURL(blob)), e = (this.box = document.createElement('div')); e.className = 'p-photo'; e.innerHTML = '<img alt="合照"><div><a>存到手机</a><button>好</button></div>'; e.querySelector('img').src = u; const a = e.querySelector('a'); a.href = u; a.download = `${D.name}-${day}.jpg`; a.onclick = () => this.g.hud.toast('存好啦。也可以按住照片来存', 3000); e.querySelector('button').onclick = () => this.hide(); this.g.input?.unlock?.(); setTimeout(() => { if (this.box === e) this.g.hud.hud.append(e); }, 500); }
  hide() { this.box?.remove(); this.box = null; if (this.url) { const u = this.url; this.url = null; setTimeout(() => URL.revokeObjectURL(u), 20000); } }
  // ---------- 画 ----------
  frame(r, dt) {
    const g = this.g, B = g.play.bits, c = g.world.camera, cp = c.position, e = c.matrixWorldInverse.elements, t = performance.now() / 1000, see = (x, z, far) => { const dx = x - cp.x, dz = z - cp.z, d = Math.hypot(dx, dz); return d < far && (d < 6 || -(e[2] * dx + e[10] * dz) > 0) ? d : 0; };
    for (const q of this.L) {
      const d = see(q.x, q.z, 75); if (!d) continue; const w = this.lit.get(q.i), y = q.y, a = w == null ? 1 : 1 - ease(clamp((r.time - w) / 0.7, 0, 1)), br = 1 + Math.sin(t * 1.3 + q.ph * 6.28) * 0.05; // 睡着的：一团灰蓝的雾，一呼一吸
      if (a > 0.02) { q.K.fog.forEach(([h, s], i) => B.put(TILE.puff, q.x + Math.sin(q.ph * 9 + i * 2.4) * 0.16, y + h, q.z + Math.cos(q.ph * 9 + i * 2.4) * 0.16, s * br * (1 + (1 - a) * 0.8), NAP, 0.6 * a, 0, q.ph * 6 + i)); if (d < 42 && a > 0.9) for (let k = 0; k < 2; k++) { const p = (t * 0.36 + q.ph + k * 0.5) % 1; B.put(TILE.hu, q.x + 0.25 + p * 0.35 + Math.sin(p * 5) * 0.08, y + q.K.top + 0.25 + p * 0.9, q.z, 0.11 + p * 0.11, [1.5, 1.6, 1.8], Math.sin(p * Math.PI) * 0.95, 0, -0.15 + p * 0.3); } }
      if (w != null) { const k = ease(clamp((r.time - w) / 0.5, 0, 1)), pop = Math.max(0, 1 - (r.time - w) / 0.9); B.put(TILE.glow, q.x, y + q.K.top - (q.k === 3 ? 0 : 0.35), q.z, 0.85 + pop * 0.5, q.K.c, (k * (q.k === 3 ? 0.5 : 0.24) + pop * 0.2) * clamp((d - 1) / 6, 0.25, 1), 1); /* 离得近就淡一点，不晃眼 */ }
      const s = this.solo.get(q.i); if (s && w == null) { const n = Math.floor(s); for (let i = 0; i < BUDDY; i++) { const A = (i / BUDDY) * 6.283; B.put(TILE.star, q.x + Math.sin(A) * 0.95, y + 0.25, q.z + Math.cos(A) * 0.95, i < n ? 0.13 : 0.07, i < n ? [1.7, 1.2, 0.35] : [0.8, 0.85, 1], i < n ? 1 : 0.6); } const f = clamp(s / BUDDY, 0, 1), rad = 6 * (1 - f) + 0.12, A = s * 1.5 + q.ph * 6; B.put(TILE.fly, q.x + Math.sin(A) * rad, y + 1.1 + (1 - f) * 1.6 + Math.sin(s * 5) * 0.12, q.z + Math.cos(A) * rad, 0.22, [1.6, 0.9, 0.3], clamp(s * 1.5, 0, 1), 0, Math.sin(s * 3) * 0.3, 0.35 + Math.abs(Math.sin(s * 13)) * 0.65); }
    }
    if (this.lampK > 0) for (const l of g.splash?.s?.L || []) { const n = this.lampK * clamp((Math.hypot(l.x - cp.x, l.z - cp.z) - 1) / 9, 0.2, 1); B.put(TILE.glow, l.x, 0.5, l.z, 1.2, [1.6, 1.05, 0.35], n * 0.5, 1); B.put(TILE.glow, l.x, 1.0, l.z, 0.55, [1.6, 1.4, 0.8], n * 0.35, 1); }
    this.fountain(r, dt); if (this.shot) { this.shot = false; this.photo(r); }
  }
  /** 喷泉中间那一道：醒一样，高一截。水珠借 水花.js 的，和它们一起画，不多画一次 */
  fountain(r, dt) { const SP = this.g.splash, cp = this.g.world.camera.position; this.surge = Math.max(0, this.surge - dt * 0.7); const k = this.lit.size / Math.max(1, this.L.length), end = this.F != null ? clamp((r.time - this.F) / (T.end - 1), 0, 1) : 0; this.jet += ((k ? 0.5 + k * 5.5 + (this.F != null ? 2.5 : 0) : 0) * (end >= 1 ? 0 : 1) - this.jet) * (1 - Math.exp(-dt * 1.6)); if (!SP?.drop || this.jet < 0.2 || Math.hypot(cp.x - FTN[0], cp.z - FTN[1]) > 80) return; const h = this.jet + this.surge * 1.6, v = Math.sqrt(2 * 17 * h); for (let n = SP.num(dt * (26 + h * 12)); n-- > 0; ) { const a = R() * 6.283, o = R() * 0.5; SP.drop(FTN[0] + Math.cos(a) * 0.08, TOP, FTN[1] + Math.sin(a) * 0.08, Math.cos(a) * o, v * rr(0.72, 1.02), Math.sin(a) * o, rr(0.14, 0.32), 4 + ((R() * 4) | 0), { life: Math.min(1.7, (v / 17) * 1.5 + 0.35), drag: 0.12, a: 0.9 }); } }
  end() { this.dots(null); this.lampK = 0; this.lullOn = false; if (this.quiet) { this.quiet = false; this.g.sound?.auto?.(); } this.L = []; }
  dispose() { this.hide(); this.dots(null); }
}
void THREE;

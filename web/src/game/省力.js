// 慢手机自己省力。底座加一行（游戏.js，放在 收集(), 画画() 后面）：import { 省力 } from './省力.js';   this.mods.push(省力(this.params));
//
// 连着几秒一帧都太长，就少画一点；连着 10 秒都轻快，再升一档回来。
//   电脑、平板（两档）：第 1 档清晰度 ×0.85，草叶、水珠、蝴蝶少一半，会动的影子只留近处；第 2 档 ×0.7，草叶不画。等 3 秒。平板平常按一倍画。
//   手机（三档）：平常按 1.5 倍画，慢了 1.25、1、0.8。1.25 只降清晰度，1 起草叶、水珠、蝴蝶少一半，0.8 草叶不画。等 2 秒，从变慢算起 3 秒里就降。
// 防来回跳：升回去不到 20 秒又变慢，下回就多等一倍才升（10、20、40……最多 5 分钟），哪一档都算。
// 手机画不过来，会正好落在一秒 30 帧（一帧 33.3 毫秒），看着和「省电时自己锁 30 帧」一样。所以手机到 32.5 毫秒就试着降：降了有用就留着；
// 档档降过、一帧长短没变，就是自己锁的，升回最清楚那档，往后过了 35.5 毫秒才算慢；哪天又跑回 60 帧，就忘掉这回事。
// 不算数的帧：切走再回来、正在下东西、刚转屏、刚换过档的头一秒半。
// 网址 ?save=0 关掉，?save=1、2（手机还有 3）钉在那一档（截图对比用）。g.saver.档 是现在第几档，g.saver.记 是换档的记录。
export const SV = { 慢: 0.0335, 快: 0.021, 等慢: 3, 等快: 10, 最久: 300, 反悔: 20, 歇: 1.5, 清: [1, 0.85, 0.7], 草: [1, 0.5, 0], 珠: [1, 0.5, 0.5], 少: 1 };
export const 手机SV = { ...SV, 疑: 0.0325, 等慢: 2, 清: [1.5, 1.25, 1, 0.8], 草: [1, 1, 0.5, 0], 珠: [1, 1, 0.5, 0.5], 少: 2 }; // 清：手机写的就是几倍；疑：还没认出是不是锁 30 帧时用的线；少：从第几档起少画水珠和蝴蝶

/** 只管什么时候换档，不碰画面，能单独试。每帧给间隔（秒），回新的档或 null */
export class SaveClock {
  constructor(o = SV) { this.o = o; this.档 = 0; this.t = 0; this.e = 1 / 60; this.坏 = 0; this.好 = 0; this.等 = o.等快; this.升 = -1e9; this.停 = 0; this.禁 = 0; this.原 = 0; this.锁 = false; this.底 = o.清.length - 1; }
  /** 接下来几秒不算数 */
  缓(s = this.o.歇) { this.停 = Math.max(this.停, this.t + s); this.坏 = this.好 = 0; this.e = 0; }
  走(dt) {
    const o = this.o; this.t += dt; if (dt > 0.24) { this.缓(); return null; } if (this.t < this.停) return null; this.e = this.e ? this.e + (Math.min(dt, 0.1) - this.e) * 0.06 : Math.min(dt, 0.03); // 最近十几帧的平均，按帧算，偶尔一帧很长不算
    if (this.e > (o.疑 ? (this.锁 ? 0.0355 : o.疑) : o.慢)) { this.坏 += dt; this.好 = 0; } else { this.坏 = 0; this.好 = this.e < o.快 ? this.好 + dt : 0; if (this.好) this.锁 = false; }
    if (this.坏 > o.等慢 && (this.t > this.禁 || (o.疑 && this.e > 0.0355))) {
      if (this.档 < this.底) { if (this.档 === 0) this.原 = this.e; if (this.t - this.升 < o.反悔) this.等 = Math.min(o.最久, this.等 * 2); return this.换(this.档 + 1); }
      if (this.原 && Math.abs(this.e - this.原) < this.原 * 0.06 && this.e < 0.0355) { this.禁 = this.t + o.最久; this.锁 = true; this.原 = 0; return this.换(0); } this.坏 = 0; // 降到底还是整整一秒 30 帧：是手机自己锁的
    }
    if (this.好 > this.等 && this.档 > 0) { this.升 = this.t; return this.换(this.档 - 1); } if (this.档 === 0 && this.t - this.升 > 120) this.等 = o.等快; return null;
  }
  换(n) { this.档 = n; this.缓(); return n; }
}

export function 省力(params = {}) { return new Saver(params); }
class Saver {
  constructor(p) { this.on = p.save !== '0'; this.钉 = /^[123]$/.test(p.save) ? +p.save : null; this.o = SV; this.钟 = new SaveClock(); this.档 = 0; this.记 = []; this.大 = ''; }
  init(g) { this.g = g; g.saver = this; const w = g.world; this.pr = w?.renderer.getPixelRatio(); this.草 = null;
    if (w?.tierName === 'low') { /* 手机档。短边 600 点以上的是平板，照旧按一倍画 */ const 平板 = Math.min(globalThis.screen?.width || 0, globalThis.screen?.height || 0) >= 600; this.pr = 1; if (!平板) this.钟 = new SaveClock((this.o = 手机SV)); const k = this.清楚(0); if (k !== w.renderer.getPixelRatio()) w.renderer.setPixelRatio(k); }
    this.vis = () => this.钟.缓(2.5); if (typeof document !== 'undefined') document.addEventListener?.('visibilitychange', this.vis); if (this.钉) this.用(Math.min(this.钉, this.钟.底)); }
  /** 第 n 档按几倍画。不超过屏幕自己的倍数 */
  清楚(n) { const k = this.pr * this.o.清[n]; return this.g.world.tierName === 'low' ? Math.min(globalThis.devicePixelRatio || 1, k) : k; }
  frame(dt) {
    if (!this.on || this.钉 !== null) return; const g = this.g, w = g.world, s = `${g.root?.clientWidth}x${g.root?.clientHeight}`; if (s !== this.大) { this.大 = s; this.钟.缓(); } if (w.wanting || (this.下 = Object.keys(w.pk?.pending || {}).length)) { this.钟.缓(0.8); return; }
    const n = this.钟.走(dt); if (n !== null) this.用(n);
  }
  用(n) {
    const g = this.g, w = g.world, r = w.renderer, o = this.o, 少 = n >= o.少, was = this.档; if (n === was) return; this.档 = n; this.记.push([Math.round(performance.now() / 1000), was, n]); if (this.记.length > 40) this.记.shift();
    const 试 = (f) => { try { f(); } catch (e) { console.warn('省力：有一样没调成', e); } };
    试(() => { r.setPixelRatio(this.清楚(n)); w.resize(g.root.clientWidth, g.root.clientHeight); });
    试(() => { const x = w.外景; if (x?.改 && x.o) { this.草 ??= x.o.草; x.改({ 草: this.草 * o.草[n] }); } });
    试(() => { const s = g.splash; if (s?.T) { this.珠 ||= s.T; s.T = 少 ? { ...this.珠, k: this.珠.k * o.珠[n] } : this.珠; } });
    试(() => { const f = g.mods.map((m) => m.fly).find((q) => q?.B && q.g); if (f) { this.蝶 ||= f.B; f.B = 少 ? this.蝶.filter((_, i) => i % 2 === 0) : this.蝶; } });
    试(() => { const c = w.sun?.castShadow && w.sun.shadow.camera; if (c) { this.影 ||= c.right; const k = 少 ? this.影 * 0.5 : this.影; Object.assign(c, { left: -k, right: k, top: k, bottom: -k }); c.updateProjectionMatrix(); } });
  }
  dispose() { if (typeof document !== 'undefined') document.removeEventListener?.('visibilitychange', this.vis); if (this.g?.saver === this) delete this.g.saver; }
}

// 挡错：哪个玩法抛错，只丢它自己这一帧，画面和别的玩法照走。联网的坏数、模型缺件都靠它兜底。
// 用法（游戏.js 的 frame）：G.tick(now) 一帧一次；G.run(玩法, 'step', a, b)；G.base('身体', () => …) 是底子，抛错也不歇。
const 连 = 60, 歇 = 5000;
export class Guard {
  constructor() { this.B = new Map(); this.now = 0; this.core = new Set(); } // core：玩具、联网、直连、开场。它们歇了就下不了车、看不见人，所以只丢那一帧，不歇
  /** 数连着坏了几帧：玩法连坏 60 帧，歇 5 秒再试 */
  tick(now) { this.now = now; for (const r of this.B.values()) { r.n = r.hit ? r.n + 1 : 0; r.hit = false; if (r.n >= 连 && !r.core) { r.n = 0; r.off = now + 歇; r.rest++; } } }
  run(m, k, a, b) { const f = m[k]; if (!f || (this.B.size && this.B.get(m)?.off > this.now)) return; try { f.call(m, a, b); } catch (e) { this.note(m, k, e); } }
  base(name, f) { try { f(); return true; } catch (e) { this.note(name, '', e); return false; } }
  /** 控制台只记头一次，再就是满 60、600、6000 次时记个数 */
  note(m, k, e) {
    let r = this.B.get(m); if (!r) this.B.set(m, (r = { name: typeof m === 'string' ? m : m.name || m.constructor?.name || '玩法', core: typeof m === 'string' || this.core.has(m), n: 0, hit: false, off: 0, rest: 0, all: 0, seen: new Set() })); r.hit = true; r.all++;
    if (!r.seen.has(k)) { r.seen.add(k); console.error('挡住一个错：', r.name, k, e); } else if (r.all === 60 || r.all === 600 || r.all === 6000) console.warn('还在错：', r.name, k, r.all, '次');
  }
  /** 「互动」提示是一层套一层的：哪层算坏了就跳过那层，别的钮照样能按 */
  tips(H) {
    const end = H.tip; let i = 0, cur = (...a) => { try { return end.apply(H, a); } catch (e) { this.note('提示', '牌子', e); } }; // 最里面这层不抛，外面才不会一层层重来
    Object.defineProperty(H, 'tip', { configurable: true, enumerable: true, get: () => cur, set: (f) => { const old = cur, k = `第 ${++i} 层`; cur = (...a) => { try { return f.apply(H, a); } catch (e) { this.note('提示', k, e); return old(...a); } }; } });
  }
  /** 画一帧。连着二十帧都画不出，就一半一半地试，找出画不了的那件，只把它藏起来 */
  paint(W) {
    if (this.base('画面', () => W.render())) { this.dark = 0; return; } W.renderer.setRenderTarget?.(null); if ((this.dark = (this.dark || 0) + 1) < 20) return; this.dark = 0;
    const L = [], on = (l, v) => { for (const [o, k] of l) o.layers.mask = v ? k : 0; }, ok = () => { try { W.render(); return true; } catch { return false; } }; W.scene.traverseVisible((o) => { if (o.isMesh || o.isPoints || o.isLine || o.isSprite) L.push([o, o.layers.mask]); });
    on(L, false); if (!ok()) { on(L, true); return; } // 一件都不画还是不行：不是哪件的事，等下回
    const fix = (l) => { on(l, true); if (ok()) return; on(l, false); if (l.length < 2) { console.warn('藏起一件画不了的：', l[0][0].name || l[0][0].type); return; } const h = l.length >> 1; fix(l.slice(0, h)); fix(l.slice(h)); }; fix(L);
  }
}

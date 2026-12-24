// 自动带路：第一次来的人，喷泉那一课学完，地上自己冒出虚线去过山车；坐完下来，虚线接着去小朋友区。线怎么找、怎么画都用 图纸.js 的 g.map.lead。
// 接法（底座加）：import { 带路 } from './带路.js';   this.mods.push(带路());   放在图纸、设置后面。
// 不缠人：离开线 15 米以上满 10 秒就收掉，不再提；去过的地方不带；自己点了图纸就听他的；牵在后面、趴在背上的人不另外出线；老玩家不带。
import * as THREE from 'three';
import { S } from './身体.js';

export const RULE = { STAND: 1, TURN: 0.9, OFF: 15, OFF_T: 10, LOSE: 25, EDGE: 12 }; // 落地站稳几秒才出线；镜头转几秒；离线多远、多久就收；还没出线就跑开多远算了；小箭头最多留几秒
const SAY = '跟着虚线走', POOL = [0, 46, 20], wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)), _v = new THREE.Vector3();
/** 离一条折线多远（只看平面） */
export function away(P, x, z) { let m = 1e9; for (let i = 0; i < P.length; i++) { const a = P[Math.max(0, i - 1)], b = P[i], dx = b[0] - a[0], dz = b[2] - a[2], l = dx * dx + dz * dz, k = l ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[2]) * dz) / l)) : 0; m = Math.min(m, Math.hypot(a[0] + dx * k - x, a[2] + dz * k - z)); } return m; }

export function 带路() {
  const off = new AbortController(), sig = { signal: off.signal, passive: true }, down = new Set(), done = new Set(); let g, op = null, was = '', rode = false, pend = null, own = null, line = null, out = 0, turn = null, edge = null, mark = null, idle = 0;
  const fresh = () => !!op && op.old === false && op.page === 'gone' && !op.hold; // 开场那一次就是第一次来
  const behind = () => { const L = g.net?.hold?.links, me = g.net?.slot; return !!L && (L.to(me) != null || L.carrier(me) != null); };
  const ask = (k) => { if (fresh() && !done.has(k) && !g.map?.seen?.has(k)) pend = { k, x: g.body.x, z: g.body.z, t: 0 }; };
  const drop = () => { own = line = turn = edge = null; if (mark) mark.style.display = 'none'; };

  /** 什么时候该带 */
  function watch() {
    const b = g.body, T = g.toys, l = op?.lesson || ''; if (was && !l && (b.vy > 2 || Math.hypot(b.x - POOL[0], b.z - POOL[1]) < POOL[2])) ask('coaster'); was = l; // 被水柱顶起来就是学会了；没学完就跑远的，不算
    if (T?.sit?.kind === 'co') { if (T.co?.phase === 'run') rode = true; } else if (rode) { rode = false; ask('fair'); }
  }
  function wait(dt) {
    const b = g.body, M = g.map; if (!M?.trail) return; if (done.has(pend.k) || M.seen.has(pend.k) || M.goal || Math.hypot(b.x - pend.x, b.z - pend.z) > RULE.LOSE) { pend = null; return; }
    const up = b.st === S.GROUND && b.ground; if (M.open || b.st === S.HELD || behind()) pend.t = 0; else if (up) pend.t += dt; if (!up || pend.t < RULE.STAND) return; // 站在水柱上会一直被顶起来，所以落地的时间加起来算
     const k = pend.k; pend = null; done.add(k); M.lead({ k }); if (!M.goal?.r) return;
    own = M.goal; line = own.r.p; out = 0; g.hud.toast(SAY, 3000); if (g.settings?.still || down.size || g.cam.idle < 0.3) edge = { t: 0, see: 0 }; else { const p = head(5); if (p) turn = { a: g.cam.yaw, q: g.cam.pitch, up: Math.max(0, g.cam.F.camPitch - g.cam.pitch), d: wrap(Math.atan2(p[0] - b.x, p[2] - b.z) + Math.PI - g.cam.yaw), t: 0 }; }
  }
  const head = (n) => { const t = g.map.trail; return t.P[Math.min(t.P.length - 1, t.head + n)]; };
  /** 出了线以后：跑开了、坐上了，就收 */
  function keep(dt) {
    if (g.map.goal !== own) { drop(); return; } const b = g.body, p = own.p, sit = !!g.toys?.sit; if (sit && Math.hypot(b.x - p.p[0], b.z - p.p[2]) < p.r) { g.map.stop(); drop(); return; } // 到了，都坐上去玩了
    out = !sit && away(line, b.x, b.z) > RULE.OFF ? out + dt : 0; if (out > RULE.OFF_T) { g.map.stop(); drop(); }
  }
  /** 镜头轻轻转向线头；压得太低就抬到平常高，不然线让自己的身子挡住。手指一碰就让开 */
  function look(dt) { const c = g.cam; if (down.size || c.idle < idle || g.settings?.still || c.ride) { turn = null; return; } turn.t = Math.min(1, turn.t + dt / RULE.TURN); const k = turn.t; const e = k * k * (3 - 2 * k); c.yaw = wrap(turn.a + turn.d * e); if (turn.up) c.pitch = turn.q + turn.up * e; if (k >= 1) turn = null; }
  /** 屏边的小箭头：线头在哪边就在哪边，看见线头就没了 */
  function side(dt) {
    const p = head(4), c = g.world.camera; edge.t += dt; if (!p || edge.t > RULE.EDGE) { edge = null; mark.style.display = 'none'; return; } _v.set(p[0], p[1], p[2]).applyMatrix4(c.matrixWorldInverse); const L = _v.x < 0, z = _v.z; _v.applyMatrix4(c.projectionMatrix); const see = z < 0 && Math.abs(_v.x) < 0.85 && Math.abs(_v.y) < 0.95; edge.see = see ? edge.see + dt : 0; if (edge.see > 0.4) { edge = null; mark.style.display = 'none'; return; }
    const s = mark.style, show = !see && g.body.st !== S.HELD && !g.map.open; s.display = show ? '' : 'none'; if (L !== edge.L) { edge.L = L; s.left = L ? 'calc(10px + env(safe-area-inset-left))' : 'auto'; s.right = L ? 'auto' : 'calc(10px + env(safe-area-inset-right))'; s.transform = L ? 'scaleX(-1)' : ''; }
  }
  return {
    get now() { return { pend: pend?.k || null, own: own?.p.k || null, turn: !!turn, edge: !!edge, out, done: [...done] }; },
    init(game) {
      g = game; g.guide = this; op = g.mods.find((m) => typeof m?.land === 'function' && typeof m.fly === 'function') || null; mark = document.createElement('div'); mark.className = 'd-edge'; mark.style.cssText = 'position:absolute;top:33%;width:44px;height:44px;margin-top:-22px;pointer-events:none;z-index:3;display:none;filter:drop-shadow(0 2px 4px rgba(20,40,80,.4))';
      mark.innerHTML = '<svg viewBox="0 0 44 44" width="44" height="44" aria-hidden="true"><path d="M6 15h17V6l17 16-17 16v-9H6z" fill="#ffc93c" stroke="#fff" stroke-width="5" stroke-linejoin="round"/><path d="M6 15h17V6l17 16-17 16v-9H6z" fill="#ffc93c" stroke="#2a4f8f" stroke-width="2" stroke-linejoin="round"/></svg>'; g.hud.hud.append(mark);
      g.canvas.addEventListener('pointerdown', (e) => down.add(e.pointerId), sig); for (const k of ['pointerup', 'pointercancel']) addEventListener(k, (e) => down.delete(e.pointerId), sig);
    },
    frame(dt) { if (!g.body) return; watch(); if (pend) wait(dt); if (own) keep(dt); if (turn) look(dt); if (edge) side(dt); idle = g.cam.idle; },
    dispose() { off.abort(); mark?.remove(); if (g?.guide === this) delete g.guide; },
  };
}

// 给游戏.js 用的插件：一行接好小人的声音、各处的水声鸟声、背景音乐。门、过山车、会转的、坐下、表情也自己认（看 game.toys）。
//   import { soundMod } from './声音/接好.js';
//   game.mods.push(soundMod());            // 在 game.start() 之前
// 可选：soundMod({ music: false })         // 音乐自己管（开小游戏时：snd.music('小游戏')，完了：mod.auto()）
//      soundMod({ who: '妈妈' })           // 自己是谁（小孩 妈妈 外婆 奶奶 爸爸 外公 爷爷），嗓音跟着变；中途换人写 snd.me = '爷爷'
//      soundMod({ night: () => true })     // 天黑了就放「夜晚」
// 别的小人：每帧 mod.other(id, {x,y,z,vx,vz,st}, dt)；他们的事件 mod.otherEvent(id, k, v, pos, who)；走了 mod.leave(id)
import { snd } from './声音.js';
import { matAt, roomAt } from './地面.js';
const G = 0, AIR = 1, ROLL = 4, SWIM = 7; // 和身体.js 的 S 一样
// 一直响的地方：[声音, x, y, z, 大小]（three 坐标）
export const SPOTS = [['喷泉', 0, 2.5, 46, 1], ['瀑布', -13.8, 5.2, 14.6, 0.8], ['溢水', 0, 10.2, -26.6, 0.6], ['水面', 0, 0, -65, 0.6], ['旋转木马曲', -58.5, 1.5, 19.5, 0.8]];

export function soundMod({ music = true, night = () => false, spots = SPOTS, who } = {}) {
  let g, t = 0, hold = false, now = null, bird = 4, last = AIR, sat = null, face = null, co = {}, spun = false; const hs = [], open = new Map(), acts = new Map();
  const mat = (b) => (b.water ? '水' : matAt(b.x, b.y, b.z));
  const at3 = (x, y, z) => ({ x, y, z });
  /** 门：开了、关了，响一声。刚进来时已经开着的不响 */
  function doors(T) { for (const q of T.doors || []) { const was = open.get(q); if (was === q.open) continue; open.set(q, q.open); if (was === undefined) continue; const at = at3(q.cx, q.y0 + 1, q.cz), n = q.L[0].node; if (/铁|GATE|闸/i.test(n)) { snd.play('铁门_吱呀', { at }); if (!q.open) snd.play('咣', { at, delay: 0.9, vol: 0.6 }); } else if (/车库|冷库|谷仓/.test(n)) snd.play('大门_吱呀', { at }); else if (/矮|栅|树屋|柜/.test(n)) snd.play('门_吱呀', { at }); else snd.play(q.open ? '开门' : '关门', { at, delay: q.open ? 0 : 0.3 }); } }
  /** 过山车：爬坡咔嗒，冲下来轰隆，进站刹车、叮叮 */
  function coaster(c, dt, riding) {
    const m = c.M[0].elements, at = at3(m[12], m[13], m[14]), run = c.phase === 'run', v = run && co.s !== undefined && dt > 0 ? Math.max(0, (c.s - co.s) / dt) : 0; co.v = (co.v || 0) + (v - (co.v || 0)) * Math.min(1, dt * 6); const up = m[13] - (co.y ?? m[13]); co.up = (co.up || 0) + (up / Math.max(dt, 1e-3) - (co.up || 0)) * Math.min(1, dt * 5); co.s = run ? c.s : undefined; co.y = m[13];
    if (c.phase === 'count' && c.left < 2 && !co.go) { co.go = true; snd.play('过山车出发', { at }); } if (c.phase !== 'count') co.go = false;
    if (run) { const cl = co.up > 0.3 && co.v < 4.5; co.a ||= snd.loop('过山车咔嗒', { at, vol: 0 }); co.b ||= snd.loop('过山车跑', { at, vol: 0 }); co.a.move(at); co.b.move(at); co.a.vol(cl ? 1 : 0); co.b.vol(cl ? 0.12 : Math.min(1, Math.max(0.1, co.v / 13))); co.b.rate(Math.min(1.5, 0.7 + co.v / 26)); co.cool = (co.cool || 0) - dt; if (co.up < -3 && co.v > 8 && co.cool < 0) { co.cool = 6; snd.play('过山车呼啸', { at }); if (riding) snd.play('耶呼', { delay: 0.2 }); } if (c.left < 2.2 && !co.br) { co.br = true; snd.play('过山车刹车', { at }); } } else if (co.a) { co.a.stop(0.3); co.b.stop(0.4); co.a = co.b = null; co.br = false; snd.play('叮当铃', { at }); }
  }
  /** 会转的：找到摩天轮、咖啡杯、木马的中心，各放一个一直响的 */
  function spins(T) { const got = {}; for (const s of T.seats?.values() || []) if (s.kind === 'spin' && s.center && !got[s.label + Math.round(s.center.x)]) { got[s.label + Math.round(s.center.x)] = 1; const n = /摩天轮/.test(s.label) ? '摩天轮' : '旋转木马转'; hs.push(snd.loop(n, { at: s.center, rate: /咖啡/.test(s.label) ? 1.2 : 1 })); } }
  function toys(dt) { const T = g.toys; if (!T) return; doors(T); if (!spun && T.seats?.size) { spun = true; spins(T); } if (T.co) coaster(T.co, dt, T.sit?.kind === 'co'); if (T.sit !== sat) { if (T.sit) snd.play(T.sit.kind === 'co' ? '压杆' : /凳|椅/.test(T.sit.label) && !/沙发/.test(T.sit.label) ? '坐下_木' : '坐下'); sat = T.sit; } const e = T.emote; if (e && e !== face && e.act !== 'laugh') snd.emote(e.act); face = e; }
  return {
    snd,
    init(game) { g = game; if (who) snd.me = who; snd.init(); for (const [n, x, y, z, v] of spots) if (snd.has(n)) hs.push(snd.loop(n, { at: { x, y, z }, vol: v })); },
    event(k, v) { snd.body(k, v); },
    /** 小游戏想自己换曲：hold(true) 后这里不管；auto() 交回来 */
    hold(x = true) { hold = x; }, auto() { hold = false; now = null; },
    frame(dt) {
      const b = g.body; if (!b) return; snd.listen(g.world.camera, g.view || b); const run = b.st === G && b.ground;
      snd.feet('me', b, run ? b.speed : 0, run && b.speed >= 0.4 ? mat(b) : '草', dt); snd.rolling('me', b.st === ROLL && b.ground, b.speed);
      if (b.st === SWIM && b.speed > 0.8 && (this.sw = (this.sw || 0) - dt) < 0) { this.sw = 0.62; snd.play('划水', { vol: 0.8 }); }
      toys(dt); if (last === 5 && b.st === 6) snd.body('getup'); last = b.st;
      if ((t -= dt) < 0) { t = 0.5; const r = roomAt(b.x, b.y, b.z), inn = !!r && r[0] !== 'RF'; if (music && !hold) { const w = night() ? '夜晚' : inn ? '城堡里' : '花园白天'; if (w !== now && snd.names().includes(w)) { now = w; snd.music(w, 3); } }
        if (!inn && !night() && (bird -= 0.5) < 0 && snd.has('小鸟')) { bird = 3 + Math.random() * 8; const a = Math.random() * 6.28, d = 6 + Math.random() * 12; snd.play('小鸟', { at: { x: b.x + Math.cos(a) * d, y: b.y + 4, z: b.z + Math.sin(a) * d }, vol: 0.7 }); } }
    },
    other(id, p, dt) { if (acts.get(id) !== p.act) { acts.set(id, p.act); if (p.act) snd.emote(p.act, { at: p, who: p.who }); } const sp = Math.hypot(p.vx || 0, p.vz || 0), run = p.st === G; if (snd.dist(p) > 20) { snd.rolling(id, false, 0, p); return; } snd.feet(id, p, run ? sp : 0, run && sp >= 0.4 ? matAt(p.x, p.y, p.z) : '草', dt); snd.rolling(id, p.st === ROLL, sp, p); },
    otherEvent(id, k, v, at, w = '小孩') { snd.body(k, v, { at, who: w }); },
    leave(id) { snd.gone(id); acts.delete(id); },
    dispose() { for (const h of hs) h.stop(); snd.dispose(); },
  };
}

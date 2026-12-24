// 设置：图纸钮下面一个小喇叭（一按全静音，电脑按 N），再一个小齿轮，点开一小张纸，三个开关：小小孩、镜头别动、只走服务器。都记在这台设备上。
// 接法（底座加）：import { 设置 } from './设置.js';   this.mods.push(设置());   放在图纸、屋里亮后面。
// 别人要问：g.settings.tiny（小小孩）、g.settings.still（镜头别动）、g.settings.mute（静音）、g.settings.relay（只走服务器）。改用 g.settings.set('tiny', true)。
import * as THREE from 'three';
import './设置.css';
import { S, inPoly } from './身体.js';
import { PEOPLE } from './人物.js';
import { snd } from './声音/声音.js';
import { NOHOST } from './联网/锁门.js';

const KEY = 'castle-设置', now = () => performance.now(), el = (tag, cls, html = '') => { const e = document.createElement(tag); e.className = cls; e.innerHTML = html; return e; };
const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || 'null') || {}; } catch { return {}; } };
const HORN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="f" d="M3.500 9.300h3.700L12 5.200v13.600l-4.800-4.100H3.500z"/><path class="on" d="M15 9.200q2 2.800 0 5.600M17.600 6.800q3.800 5.200 0 10.400"/><path class="no" d="M15.200 9.400l5.400 5.400M20.600 9.400l-5.400 5.400"/></svg>';
const GEAR = `<svg viewBox="0 0 24 24" aria-hidden="true"><path class="f" d="${Array.from({ length: 32 }, (_, i) => { const a = ((i - 0.5) / 32) * Math.PI * 2, r = i % 4 < 2 ? 9.6 : 7; return `${i ? 'L' : 'M'}${(12 + Math.cos(a) * r).toFixed(2)} ${(12 + Math.sin(a) * r).toFixed(2)}`; }).join('')}Z"/><circle cx="12" cy="12" r="3.100" class="h"/></svg>`;
const ROWS = [
  ['tiny', '小小孩', '只留摇杆和一个大按钮，碰到矮墙自己跳过去'],
  ['still', '镜头别动', '画面不自己转，也不晃。坐车头晕的人请打开'],
  ['nodraw', '不看别人的画', '别人画的都不显示，自己画的还在。只管这台设备'],
  ['relay', '不直接连别人', '打开后，几台机器都从城堡的服务器转一下，会慢一点'],
];

// ---------- 矮墙：往前推着走不动时，前面是不是一跳就过得去 ----------
const _o = new THREE.Vector3(), _d = new THREE.Vector3(), _v = new THREE.Vector3();
/** 朝 (x, z) 走，前面挡着的有多高：0.4 到 1.15 米、上头空着、那边落得下脚，就回高度；不能跳回 0。楼上只许跳进水池：矮沿外面就是屋檐，连跳两下会掉下去 */
export function hurdle(col, b, x, z) {
  _d.set(x, 0, z); const free = (h, l) => col.ray(_o.set(b.x, b.y + h, b.z), _d, l) >= l; if (free(0.42, 0.85)) return 0;
  const top = [0.6, 0.75, 0.9, 1.05, 1.15].find((h) => free(h, 1)); if (!top || !free(top + 0.3, 1) || !free(top + 0.75, 1)) return 0;
  for (const l of [0.95, 1.35]) { const X = b.x + x * l, Z = b.z + z * l; if (b.waters?.some((w) => Math.abs(w.y - b.y) < 1.4 && inPoly(X, Z, w.poly))) continue; if (b.y > 2.3) return 0; const q = col.down(X, b.y + top + 0.45, Z, top + 1.65); if (!q || q.ny < 0.6) return 0; } return top;
}

// ---------- 坐过山车的远看：站在一处不动，把整条轨道看全 ----------
/** pts 是轨道上的点；回 { p 站哪, c 看哪, fit 看不看得全 }。十六个方向里挑离得近、又没有墙挡住的 */
export function farView(pts, tan, aspect, col, max = 125) {
  const b = new THREE.Box3().setFromPoints(pts), c = b.getCenter(new THREE.Vector3()), R = new THREE.Vector3(), U = new THREE.Vector3(), th = tan * aspect; let best = null;
  for (const up of [0.3, 0.45]) for (let i = 0; i < 16; i++) {
    const a = (i / 16) * Math.PI * 2, D = new THREE.Vector3(Math.sin(a) * Math.cos(up), Math.sin(up), Math.cos(a) * Math.cos(up)); R.set(Math.cos(a), 0, -Math.sin(a)); U.crossVectors(D, R); let d = 0;
    for (const p of pts) { _v.copy(p).sub(c); d = Math.max(d, _v.dot(D) + Math.max(Math.abs(_v.dot(R)) / th, Math.abs(_v.dot(U)) / tan) * 1.1); }
    const l = Math.min(d, max), p = c.clone().addScaledVector(D, l); let hid = 0, n = 0; for (let k = 0; k < pts.length; k += 6) { _d.copy(pts[k]).sub(p); const s = _d.length(); _d.divideScalar(s); n++; if (col.ray(p, _d, s - 1.5, true) < s - 1.6) hid++; }
    const bad = d * (1 + (hid / n) * 3); if (!best || bad < best.bad) best = { p, c, fit: d <= max, bad, hid: hid / n };
  } return best;
}

export function 设置() {
  const st = read(), off = new AbortController(), sig = { signal: off.signal }; let g, box, horn, gear, paper, big, mine, open = false, op = null, sat = null, satT = 0, undo = null, asked = 0, hopT = 0, tryT = 0, pushT = 0, fail = null;
  snd.muted = !!st.mute; // 声音还没开就先记上，开起来就是静的
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch { /* 存不了，这次有效 */ } };
  /** 手指点一下。用按下那一刻，不用 click：一只手指推着摇杆时，第二只手指点不出 click */
  const tap = (e, f) => { e.tabIndex = -1; e.addEventListener('pointerdown', (q) => { if (q.button) return; q.preventDefault(); q.stopPropagation(); f(); }, { ...sig, passive: false }); e.addEventListener('click', (q) => { if (!q.detail) f(); }, sig); };
  const toast = (t, ms = 1600) => g.hud.toast(t, ms);

  const mod = {
    get mute() { return !!st.mute; }, get tiny() { return !!st.tiny; }, get still() { return !!st.still; }, get nodraw() { return !!st.nodraw; }, get relay() { return !!g?.net?.relay; }, get open() { return open; },
    set(k, v) { v = !!v; if (k === 'relay') g.net.relay = v; else { st[k] = v; save(); } if (k === 'mute') snd.mute(v); if (k === 'tiny') { hopT = pushT = 0; g.input.release('use'); } paint(); return v; },
    init(game) {
      g = game; g.settings = mod; op = g.mods.find((m) => typeof m?.land === 'function' && typeof m.fly === 'function') || null; const H = g.hud.hud; big = g.hud.q('.g-btns .j');
      box = el('div', 's-box'); horn = el('button', 's-b s-horn', HORN); gear = el('button', 's-b s-gear', GEAR); gear.setAttribute('aria-label', '设置'); box.append(horn, gear); paper = el('div', 's-paper'); paper.hidden = true; paper.setAttribute('role', 'dialog'); mine = el('div', 's-me', '<i></i>'); mine.hidden = true; H.append(box, paper, mine);
      tap(horn, loud); tap(gear, () => show(!open)); paper.addEventListener('pointerdown', (e) => e.stopPropagation(), sig);
      const k = g.hud.q('.g-keys'); k?.append(el('span', '', '<b>N</b>静音'));
      addEventListener('pointerdown', (e) => { if (open && !paper.contains(e.target) && !gear.contains(e.target)) show(false); }, { ...sig, capture: true });
      addEventListener('keydown', key, { ...sig, capture: true }); addEventListener('keyup', (e) => { if (e.code === 'Space') g.input.release('use'); }, sig);
      addEventListener('focus', () => { if (snd.woke) snd.wake(); }, sig); // 接完电话、切回来：声音自己接上。静不静音不变
      const B = g.hud.q('.g-btns'); B?.addEventListener('pointerdown', press, { ...sig, capture: true, passive: false }); for (const n of ['pointerup', 'pointercancel']) B?.addEventListener(n, () => g.input.release('use'), sig);
      if (g.cam) undo = calm(g.cam); snd.mute(!!st.mute); paint();
    },
    input(I, inp) { if (st.tiny && g.body) easy(inp); },
    frame(dt) {
      rest(dt || 0); const T = g.toys; if ((T?.sit || null) !== sat) { sat = T?.sit || null; satT = now(); } if (open && g.map?.open) show(false);
      const w = st.tiny ? word() : ''; if (big && w !== (big.dataset.say || '')) { if (w) big.dataset.say = w; else delete big.dataset.say; }
      if (op && !asked && op.page === 'gone' && !op.hold) { asked = now(); if (st.asked || st.tiny || PEOPLE[g.net.look?.[0]]?.[0] !== 'sister') asked = -1; } if (asked > 0 && now() - asked > 1500 && !open && !g.map?.open) { asked = -1; ask(); }
    },
    dispose() { off.abort(); undo?.(); box?.remove(); paper?.remove(); mine?.remove(); cup?.remove(); g?.root.classList.remove('s-tiny'); if (g?.settings === mod) delete g.settings; },
  };

  // ---------- 画 ----------
  function paint() {
    const quiet = st.mute || !g.sound; horn.classList.toggle('off', quiet); horn.setAttribute('aria-pressed', String(!!quiet)); horn.setAttribute('aria-label', quiet ? '打开声音' : '静音'); g.root.classList.toggle('s-tiny', !!st.tiny);
    for (const b of paper.querySelectorAll('[data-k]')) b.setAttribute('aria-checked', String(!!mod[b.dataset.k]));
  }
  function loud() { if (!g.sound) { toast('这一页没开声音'); return; } toast(mod.set('mute', !st.mute) ? '没声音啦' : '有声音啦'); }
  function show(v) {
    if (v === open) return; open = v; gear.classList.toggle('on', v); paper.hidden = !v; if (!v) return; g.input.unlock(); g.map?.set?.(false); paper.setAttribute('aria-label', '设置'); paper.innerHTML = '';
    for (const [k, t, s] of ROWS) { const b = el('button', 's-sw', `<span><b>${t}</b><small>${s}</small></span><i></i>`); b.dataset.k = k; b.setAttribute('role', 'switch'); tap(b, () => mod.set(k, !mod[k])); paper.append(b); } paint();
    doors();
    const thx = el('a', '', '谢谢这些作者'); thx.href = './#/credits'; thx.target = '_blank'; thx.rel = 'noopener'; thx.style.cssText = 'display:block;padding:12px 10px;margin-top:6px;font-size:16px;line-height:20px;text-align:center;color:#2a62ab';
    const home = el('a', 's-yes', '回首页'), two = el('div', 's-two'); home.href = './'; home.style.cssText = 'display:flex;align-items:center;justify-content:center;min-height:52px;color:inherit;text-decoration:none'; thx.style.flex = '1'; two.style.marginTop = '6px'; two.append(home, thx); paper.append(two); // 开新页，不关游戏
  }
  /** 锁门、请一个人出去：连着房才有，来得最早的那位能点。服务器说门变了，就照着重画 */
  const dim = (b) => { if (b.disabled) for (const q of b.querySelectorAll('b,i')) q.style.opacity = '.4'; }; // 点不了的看着也是灰的，下面那句话不淡
  function doors() {
    const N = g.net, D = N?.on && N.gate; if (!D) return; const b = el('button', 's-sw', `<span><b>锁门</b><small>${N.mine ? '锁上以后，只有现在房里的人进得来' : D.host === NOHOST ? '等开房的人回来' : `开房的${N.nick(D.host)}才能锁`}</small></span><i></i>`); b.dataset.door = '1'; b.setAttribute('role', 'switch'); b.setAttribute('aria-checked', String(D.lock)); b.disabled = !N.mine; dim(b); tap(b, () => N.lock(!N.gate?.lock)); paper.append(b); if (D.host !== NOHOST && (!N.mine || !N.who.size)) return;
    const o = el('button', 's-sw', `<span><b>请人出去</b><small>${N.mine ? '选一个人请出去，门也跟着锁上' : '等开房的人回来'}</small></span><i></i>`); o.dataset.door = '2'; o.disabled = !N.mine; dim(o); tap(o, () => { paper.innerHTML = '<h3>请谁出去？</h3>'; for (const q of N.guests()) { const e = el('button', 's-sw', '<span><b></b><small></small></span>'); e.querySelector('b').textContent = q.who; e.querySelector('small').textContent = q.name; tap(e, () => sure(q)); paper.append(e); } paper.append(back()); }); paper.append(o);
  }
  const back = () => { const e = el('button', 's-yes no', '不用'); e.style.width = '100%'; tap(e, () => show(false)); return e; };
  function sure(q) { paper.innerHTML = '<h3></h3>'; paper.querySelector('h3').textContent = `请${q.who}出去吗？`; const r = el('div', 's-two'), y = el('button', 's-yes', '请出去'); tap(y, () => { g.net.askOut(q.slot); show(false); }); r.append(y, back()); paper.append(r); }
  mod.door = () => { if (open && paper.querySelector('[data-door]')) { show(false); show(true); } };
  /** 选了妹妹：问一次要不要开小小孩 */
  function ask() { st.asked = 1; save(); show(true); paper.setAttribute('aria-label', '小小孩来玩吗'); paper.innerHTML = '<h3>小小孩来玩吗？</h3><p>打开以后，只有一个大按钮。</p>'; const r = el('div', 's-two'); for (const [t, v] of [['打开', true], ['不用', false]]) { const b = el('button', `s-yes${v ? '' : ' no'}`, t); tap(b, () => { if (v) mod.set('tiny', true); show(false); }); r.append(b); } paper.append(r); }

  // ---------- 歇歇眼睛：玩满 30 分钟，小人打个哈欠，屏上一句话加一杯水，5 秒自己走，不挡手。歇了 10 分钟以上再来，从头算 ----------
  const REST = 1800, YAWN = 2.8, yq = new THREE.Quaternion(), yo = new THREE.Quaternion(), yi = new THREE.Quaternion(); let play = st.play && Math.abs(Date.now() - st.play[1]) < 600e3 ? +st.play[0] || 0 : 0, noted = play, yawn = 0, cup = null; mod.nap = () => { play = REST; }; // nap()：试的时候不用等 30 分钟
  function rest(dt) {
    if (yawn > 0) gape(dt); if (op && (op.page !== 'gone' || op.hold)) return; play += dt; if (play - noted > 30) { noted = play; st.play = [Math.round(play), Date.now()]; save(); }
    if (play < REST || open || g.map?.open || cup) return; play = noted = 0; st.play = [0, Date.now()]; save(); yawn = YAWN; yo.set(0, 0, 0, 0);
    cup = el('div', 's-rest', '<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M14 10h36l-5 46a4 4 0 01-4 3H23a4 4 0 01-4-3z" fill="#fff" stroke="#3b78c4" stroke-width="3" stroke-linejoin="round"/><path d="M17.500 26q7-5 14.500 0t14.500 0l-3.300 29H21z" fill="#7cc8f2"/><path d="M24 34l1.600 15" stroke="#fff" stroke-width="3.500" stroke-linecap="round" fill="none"/></svg><b>歇歇眼睛，喝口水</b>'); cup.setAttribute('role', 'status'); g.hud.hud.append(cup); cup.addEventListener('animationend', () => { cup?.remove(); cup = null; }, sig);
  }
  /** 打哈欠：闭眼、张大嘴、头往后仰一点。每帧在动作摆好以后再加上去 */
  function gape(dt) {
    yawn -= dt; const k = yawn > 0 ? Math.sin(Math.PI * Math.min(1, 1 - yawn / YAWN)) ** 0.7 : 0, K = g.me.keys; if (K) for (const [n, v] of [['blink_L', k], ['blink_R', k], ['mouth_open', k], ['mouth_o', k * 0.55], ['smile', 0], ['brow_up', k * 0.5]]) if (K.d[n] !== undefined) K.v[K.d[n]] += (v - K.v[K.d[n]]) * Math.min(1, k * 3);
    const b = g.me.b?.head, r = g.me.rest?.head; if (!b || !r) return; if (b.quaternion.equals(yo)) b.quaternion.copy(yi); yi.copy(b.quaternion); yq.setFromAxisAngle(_v.set(1, 0, 0), -0.3 * k); b.quaternion.multiply(yq.premultiply(r.wi).multiply(r.w)); yo.copy(b.quaternion);
  }

  // ---------- 小小孩：一个大按钮 ----------
  /** 大按钮现在写什么：旁边有东西写「玩」，坐着写「下来」，空着就是「跳」；只是告诉一声的（车还有几秒回来、坐满啦）也还是「跳」。过山车要开了，不让一按就下车 */
  function word() { const T = g.toys, n = T?.near; if (!g.hud.tipT || (n && !Object.getOwnPropertyDescriptor(n, 't')?.get && g.hud.tipT === n.t)) return ''; /* 有的玩法把 t 做成「一问就算按下」，这里只能看，不能问 */ if (!T?.sit) return '玩'; return T.sit.kind === 'co' || now() - satT < 1200 ? '' : '下来'; }
  function press(e) { const j = e.target.closest?.('.j'); if (!j || !st.tiny || !word()) return; e.preventDefault(); e.stopPropagation(); if (e.pointerType !== 'mouse') g.input.setTouch(true); try { j.setPointerCapture(e.pointerId); } catch { /* */ } j.classList.add('down'); g.input.press('use'); }
  function key(e) {
    if (e.ctrlKey || e.metaKey || e.altKey || e.target?.closest?.('input,textarea,select')) return; if (e.code === 'KeyN' && !e.repeat) { loud(); return; } if (e.code === 'Escape' && open) { show(false); return; }
    if (e.code === 'Space' && st.tiny && g.input.enabled && word()) { e.preventDefault(); e.stopImmediatePropagation(); if (!e.repeat) g.input.press('use'); } // 电脑上空格就是大按钮
  }
  function easy(inp) {
    inp.dive = inp.roll = false; const t = now(), b = g.body; if (t < hopT) inp.jumpHeld = true; const l = Math.hypot(inp.x, inp.z), on = (b.st === S.GROUND && b.ground) || b.st === S.SWIM;
    if (l < 0.35 || !on || b.rail || t < tryT || (b.vx * inp.x + b.vz * inp.z) / l > 1) { pushT = 0; return; } pushT ||= t; if (t - pushT < 180) return; pushT = 0; tryT = t + 700; // 推着走不动有一会儿了，才看看能不能跳
    if (fail && Math.hypot(fail.x - b.x, fail.z - b.z) < 0.8 && fail.n >= 3) return; if (!hurdle(g.col, b, inp.x / l, inp.z / l)) return; fail = fail && Math.hypot(fail.x - b.x, fail.z - b.z) < 0.8 ? { ...fail, n: fail.n + 1 } : { x: b.x, z: b.z, n: 1 }; inp.jump = true; inp.jumpHeld = true; hopT = t + 380; // 同一处跳三次没过去，就不跳了
  }

  // ---------- 镜头别动：不改 镜头.js，在外面包一层 ----------
  function calm(cam) {
    const own = ['update', 'look', 'snap'], up = cam.update, look = cam.look, snap = cam.snap, F = cam.F, F2 = Object.create(F); F2.camFollowDelay = Infinity; let keep = null, far = null;
    cam.look = function (...a) { look.apply(cam, a); if (keep) keep = [cam.yaw, cam.pitch]; }; // 自己用手指转的，算数
    cam.snap = function (b, yaw) { snap.call(cam, b, yaw ?? (st.still ? cam.yaw - Math.PI : b.yaw)); if (keep) keep[0] = cam.yaw; };
    cam.update = function (dt, b, pos, inside, fast) {
      if (!st.still) { if (far) mine.hidden = true; keep = far = null; up.call(cam, dt, b, pos, inside, fast); return; }
      keep ||= [cam.yaw, cam.pitch]; [cam.yaw, cam.pitch] = keep; cam.shake = cam.lift = 0; if (op?.hold) cam.zoom = 1; const T = g.toys, R = cam.ride;
      if (T?.sit?.kind === 'co' && T.co?.phase === 'run') { wide(cam, pos, dt); return; } if (far) { far = null; mine.hidden = true; }
      F2.camDistIn = F.camDist; F2.camMaxPitch = cam.pitch; cam.F = F2; if (R) cam.ride = { yaw: cam.yaw - Math.PI, slope: 0, pitch: cam.pitch, dist: F.camDist, roof: false };
      try { up.call(cam, dt, b, pos, false, false); } finally { cam.F = F; cam.ride = R; } if (R || Math.abs(cam.fov - F.camFov) > 0.05) lens(cam);
    };
    const lens = (c, v = F.camFov) => { c.fov = v; if (c.c.fov !== c.fov) { c.c.fov = c.fov; c.c.updateProjectionMatrix(); } };
    /** 过山车：站在远处一动不动，把整条轨道看全。竖着拿手机太窄，就用广一点的眼睛。人看着小，头上放个小箭头 */
    function wide(c, pos, dt) {
      const q = c.c, n = Math.round(q.aspect * 50), V = q.aspect < 1 ? 75 : F.camFov; if (far?.n !== n) { far = { n, ...farView(g.toys.co.curve.getSpacedPoints(143), Math.tan((V * Math.PI) / 360), q.aspect, g.col) }; far.at = far.c.clone(); }
      if (!far.fit) far.at.lerp(_v.set(pos.x, pos.y, pos.z).lerp(far.c, 0.3), 1 - Math.exp(-1.2 * dt)); q.position.copy(far.p); q.lookAt(far.at); lens(c, V); c.p.set(pos.x, pos.y, pos.z); c.y = pos.y; c.dist = F.camDist; c.near = 1;
      q.updateMatrixWorld(); _v.set(pos.x, pos.y + 1.6, pos.z).project(q); mine.hidden = _v.z > 1; mine.style.left = `${((_v.x + 1) * 50).toFixed(2)}%`; mine.style.top = `${((1 - _v.y) * 50).toFixed(2)}%`;
    }
    return () => { for (const k of own) delete cam[k]; };
  }
  return mod;
}

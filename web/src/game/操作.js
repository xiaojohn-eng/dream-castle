// 操作：电脑 WASD + 空格 + 鼠标；手机左边摇杆、右边按钮、空白处拖着转镜头。两套同时开着，谁动听谁的。
import { FEEL } from './手感.js';
const KEY = { KeyW: 'u', ArrowUp: 'u', KeyS: 'd', ArrowDown: 'd', KeyA: 'l', ArrowLeft: 'l', KeyD: 'r', ArrowRight: 'r', Space: 'jump', ShiftLeft: 'roll', ShiftRight: 'roll', KeyC: 'dive', KeyJ: 'dive', KeyF: 'grab', KeyE: 'use', KeyQ: 'emote', KeyK: 'roll' };
export class Input {
  constructor(canvas, hud, onLook) {
    this.c = canvas; this.hud = hud; this.onLook = onLook; this.k = new Set(); this.joy = { x: 0, y: 0 }; this.edge = {}; this.touch = false; this.enabled = true; this.off = new AbortController(); const o = { signal: this.off.signal }, op = { signal: this.off.signal, passive: false };
    addEventListener('keydown', (e) => { if (!this.enabled || e.target.closest?.('input,textarea,select')) return; const a = KEY[e.code]; if (!a) { if (/^Digit[1-9]$/.test(e.code) && !e.repeat) this.edge.digit = +e.code[5]; return; } if (!e.repeat) this.press(a); e.preventDefault(); }, op);
    addEventListener('keyup', (e) => { const a = KEY[e.code]; if (a) this.release(a); }, o); addEventListener('blur', () => { this.k.clear(); this.joy.x = this.joy.y = 0; }, o);
    // 鼠标：点一下锁住指针转镜头；锁不住就按住拖
    let drag = null; canvas.addEventListener('pointerdown', (e) => { if (!this.enabled) return; if (e.pointerType === 'mouse') { if (document.pointerLockElement === canvas) { if (e.button === 0) this.press('dive'); if (e.button === 2) this.press('roll'); } else { drag = { id: e.pointerId, x: e.clientX, y: e.clientY, m: true }; canvas.setPointerCapture(e.pointerId); if (!this.noLock) canvas.requestPointerLock?.()?.catch?.(() => { this.noLock = true; }); } } else if (!drag) { drag = { id: e.pointerId, x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); this.setTouch(true); } }, o);
    canvas.addEventListener('pointermove', (e) => { if (document.pointerLockElement === canvas) { this.onLook(e.movementX, e.movementY, FEEL.mouseSens); return; } if (drag && drag.id === e.pointerId) { this.onLook(e.clientX - drag.x, e.clientY - drag.y, FEEL.dragSens); drag.x = e.clientX; drag.y = e.clientY; } }, o);
    const up = (e) => { if (e.pointerType === 'mouse') { this.release('dive'); this.release('roll'); } if (drag && drag.id === e.pointerId) drag = null; }; canvas.addEventListener('pointerup', up, o); canvas.addEventListener('pointercancel', up, o); canvas.addEventListener('contextmenu', (e) => e.preventDefault(), o); canvas.addEventListener('wheel', (e) => { this.edge.zoom = (this.edge.zoom || 0) + Math.sign(e.deltaY); e.preventDefault(); }, op);
    // 摇杆：左下一大片都能按，按哪儿哪儿就是中心
    const z = hud.querySelector('.g-joy'), base = z.querySelector('b'), knob = z.querySelector('i'); let jid = null, cx = 0, cy = 0; const R = 52;
    const mv = (e) => { if (e.pointerId !== jid) return; let dx = e.clientX - cx, dy = e.clientY - cy; const d = Math.hypot(dx, dy); if (d > R) { cx += dx * (1 - R / d) * 0.35; cy += dy * (1 - R / d) * 0.35; dx *= R / d; dy *= R / d; } const m = Math.min(1, d / R), dead = 0.12; const g = m < dead ? 0 : (m - dead) / (1 - dead); this.joy.x = d ? (dx / Math.max(1e-3, Math.hypot(dx, dy))) * g : 0; this.joy.y = d ? (-dy / Math.max(1e-3, Math.hypot(dx, dy))) * g : 0; knob.style.transform = `translate(${dx}px,${dy}px)`; e.preventDefault(); };
    z.addEventListener('pointerdown', (e) => { this.setTouch(true); if (jid !== null && z.hasPointerCapture(jid)) return; /* 摇杆上已经有一根手指按着，后来的不抢 */ jid = e.pointerId; const r = z.getBoundingClientRect(); cx = e.clientX; cy = e.clientY; base.style.left = `${cx - r.left}px`; base.style.top = `${cy - r.top}px`; base.classList.add('on'); z.setPointerCapture(jid); mv(e); e.preventDefault(); }, op); z.addEventListener('pointermove', mv, op); z.addEventListener('touchstart', (e) => e.preventDefault(), op); // 苹果：从屏幕左边往右滑会退回上一页，摇杆这一块不许
    const ju = (e) => { if (e.pointerId !== jid) return; jid = null; this.joy.x = this.joy.y = 0; knob.style.transform = ''; base.classList.remove('on'); base.style.left = base.style.top = ''; }; z.addEventListener('pointerup', ju, o); z.addEventListener('pointercancel', ju, o);
    for (const b of hud.querySelectorAll('[data-key]')) { const a = b.dataset.key; b.addEventListener('pointerdown', (e) => { if (e.pointerType !== 'mouse') this.setTouch(true); b.setPointerCapture(e.pointerId); b.classList.add('down'); this.press(a); e.preventDefault(); e.stopPropagation(); }, op); const u = () => { b.classList.remove('down'); this.release(a); }; b.addEventListener('pointerup', u, o); b.addEventListener('pointercancel', u, o); }
    if (matchMedia('(pointer: coarse)').matches) this.setTouch(true);
  }
  setTouch(v) { if (this.touch === v) return; this.touch = v; this.hud.classList.toggle('touch', v); }
  press(a) { this.k.add(a); this.edge[a] = true; } release(a) { this.k.delete(a); }
  /** 取走「刚按下」 */
  take(a) { const v = this.edge[a]; this.edge[a] = false; return v; }
  axis() { const k = this.k; let x = (k.has('r') ? 1 : 0) - (k.has('l') ? 1 : 0) + this.joy.x, y = (k.has('u') ? 1 : 0) - (k.has('d') ? 1 : 0) + this.joy.y; const l = Math.hypot(x, y); if (l > 1) { x /= l; y /= l; } return [x, y]; }
  unlock() { if (document.pointerLockElement === this.c) document.exitPointerLock(); }
  dispose() { this.off.abort(); this.unlock(); }
}

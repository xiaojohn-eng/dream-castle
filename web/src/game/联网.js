// 连服务端：对表、收发、断了自己接回来。不碰画面，机器人脚本也用它。
import { VER, C, SV, ERR, CODE_LEN, MOVE_LEN, OBJ_LEN, hello, ping, readMove, readObj } from './网规.js';
void VER; void C;
/** 每种消息最少多长；欢迎包要数清里头写了几个人、几件东西。不够长的不能拆，一拆就抛错 */
const 最短 = { [SV.PONG]: 9, [SV.WELCOME]: 26 + CODE_LEN, [SV.JOIN]: 6, [SV.LEAVE]: 3, [SV.EVT]: 3, [SV.OBJ]: 1 + OBJ_LEN, [SV.ERR]: 2 };
const 短了 = (v, u) => { if (!u.length || u.length < (最短[u[0]] || 1)) return true; if (u[0] !== SV.WELCOME) return false; const o = 24 + CODE_LEN + u[23 + CODE_LEN] * 5; return u.length < o + 2 || u.length < o + 2 + v.getUint16(o, true) * OBJ_LEN; };
export class Net {
  /** o: {url, lag, jit（调试用：假装网络慢）, store（记断线凭证的地方）, on: {welcome, join, leave, move, evt, obj, state, error}} */
  constructor(o) { this.o = o; this.on = o.on || {}; this.off = 0; this.samples = []; this.rtt = 0; this.ok = false; this.closed = false; this.token = null; this.code = null; this.slot = -1; this.tries = 0; this.outAt = this.inAt = 0; this.bytesIn = this.bytesOut = 0; }
  now() { return performance.now() + this.off; }
  join(code, look, token) { this.code = code || null; this.look = look; this.token = token || null; this.lostAt = 0; this.from = performance.now(); this.open(); }
  open() {
    if (this.closed) return; this.on.state?.('连接中'); let ws; try { ws = new WebSocket(this.o.url); } catch { return this.retry(); } this.ws = ws; ws.binaryType = 'arraybuffer'; clearTimeout(this.gate); this.gate = setTimeout(() => { if (this.ws === ws && ws.readyState === 0) this.lose(); }, this.slot >= 0 ? 8000 : 5000); // 头一回连，约十秒没成就说
    ws.onopen = () => { this.raw(hello(this.code, this.token, this.look)); this.burst(); };
    ws.onmessage = (e) => { this.bytesIn += e.data.byteLength; this.heard = performance.now(); this.later('inAt', () => { if (this.ws === ws) this.read(e.data); }); };
    ws.onclose = () => { if (this.ws === ws) this.lose(); }; ws.onerror = () => setTimeout(() => { if (this.ws === ws && ws.readyState !== 1) this.lose(); }, 60); // 有的只报出错、不报关了
  }
  /** 这条线断了：扔掉，再接。线其实死了、浏览器还没发现时，也从这里走 */
  lose() { const ws = this.ws; this.ws = null; if (ws) { ws.onclose = ws.onmessage = null; try { ws.close(); } catch { /* 早就关了 */ } } this.ok = false; clearInterval(this.beat); this.retry(); }
  /** 手机从后台切回来：线还活着就接着用；两秒半没回音，或者早断了，马上重接 */
  wake() { if (this.closed || this.fatal) return; if (this.ok) { const ws = this.ws, n = this.heard; this.burst(); setTimeout(() => { if (this.ws === ws && this.ok && this.heard === n) this.lose(); }, 2500); return; } this.lostAt = performance.now(); this.tries = 0; clearTimeout(this.rt); if (this.ws?.readyState !== 0) this.open(); }
  retry() { if (this.closed || this.fatal) return; const gone = performance.now() - (this.lostAt ||= this.slot >= 0 ? performance.now() : this.from); /* 从没连上过的，从头一回算起 */ this.on.state?.(this.token ? '断了，正在接回来' : '连不上，再试'); if (gone > (this.slot >= 0 ? 40000 : 9000)) { this.fatal = true; this.on.error?.(0, '连不上了，先自己玩，或刷新再试'); return; } clearTimeout(this.rt); this.rt = setTimeout(() => this.open(), Math.min(this.slot >= 0 ? 4000 : 2000, 400 * 1.7 ** this.tries++)); }
  later(k, f) { const { lag = 0, jit = 0 } = this.o; if (!lag && !jit) return f(); const t = Math.max(this[k], performance.now() + lag / 2 + Math.random() * jit); this[k] = t; setTimeout(f, t - performance.now()); }
  raw(u) { const ws = this.ws; if (!ws) return; this.later('outAt', () => { if (ws.readyState === 1) { ws.send(u); this.bytesOut += u.length; } }); }
  send(u) { if (this.ok) this.raw(u); }
  // ---------- 位置的两个口子（直连来接，见 联网接口.md） ----------
  /** 发自己的位置：u 是 19 字节的动作包（网规.js 的 move()）。直连接管时换掉 net.outMove */
  sendMove(u) { if (this.outMove?.(u) === true) return; if (this.ok) this.raw(u); } // 先走直连；服务器那条线没回音时，两台直接连着的照样看得见我走
  /** 收别人的位置：slot 几号人，v/o 指向 18 字节的内容（不含第一个字节）。直连收到包也调它；重复的、旧的 Track 自己会丢 */
  gotMove(slot, v, o) { if (slot !== this.slot) this.on.move?.(slot, readMove(v, o)); }
  burst() { clearInterval(this.beat); let n = 0; const p = () => { const t = performance.now(); if (this.asked > (this.heard || 0) && t - this.asked > (this.ok ? 8500 : 5000)) { this.lose(); return; } if (this.ws?.readyState === 1) { if (!(this.asked > (this.heard || 0))) this.asked = t; this.raw(ping(t)); } }; this.asked = 0; p(); this.beat = setInterval(() => { n++; if (n < 6 || n % 8 === 0) p(); }, 350); }
  read(buf) {
    const v = new DataView(buf), u = new Uint8Array(buf); if (短了(v, u)) { this.坏 = (this.坏 || 0) + 1; return; } // 太短的坏消息：只丢这一条，不抛错
    switch (u[0]) {
      case SV.PONG: { const t0 = v.getUint32(1, true), st = v.getUint32(5, true), t = performance.now(), rtt = Math.max(0, (t >>> 0) - t0); this.samples.push([rtt, st + rtt / 2 - t]); if (this.samples.length > 12) this.samples.shift(); let b = this.samples[0]; for (const s of this.samples) if (s[0] < b[0]) b = s; const d = b[1] - this.off; this.off += Math.abs(d) > 120 ? d : d * 0.25; this.rtt = b[0]; break; }
      case SV.WELCOME: { let o = 1; this.slot = u[o++]; this.token = u.slice(o, o + 16); o += 16; this.code = String.fromCharCode(...u.slice(o, o + CODE_LEN)); o += CODE_LEN; const st = v.getUint32(o, true); o += 4; if (!this.samples.length) this.off = st - performance.now(); const back = u[o++], n = u[o++], ps = []; for (let i = 0; i < n; i++) { ps.push({ slot: u[o], on: u[o + 1], look: [...u.slice(o + 2, o + 5)] }); o += 5; } const k = v.getUint16(o, true); o += 2; const objs = []; for (let i = 0; i < k; i++) { objs.push(readObj(v, o)); o += OBJ_LEN; } this.ok = true; this.tries = 0; this.lostAt = 0; this.o.store?.(this.code, this.token); this.on.welcome?.({ slot: this.slot, code: this.code, players: ps, objs, back: !!back }); this.on.state?.('已连上'); break; }
      case SV.JOIN: this.on.join?.({ slot: u[1], on: u[2], look: [...u.slice(3, 6)] }); break;
      case SV.LEAVE: this.on.leave?.(u[1], u[2]); break;
      case SV.MOVES: for (let o = 1; o + 1 + MOVE_LEN <= u.length; o += 1 + MOVE_LEN) this.gotMove(u[o], v, o + 1); break;
      case SV.EVT: this.on.evt?.(u[1], u[2], new Int8Array(buf, 3), u.subarray(3)); break;
      case SV.OBJ: this.on.obj?.(readObj(v, 1)); break;
      case SV.ERR: { const c = u[1]; if (c === ERR.NOROOM && this.token) this.token = null; const lost = c === ERR.NOROOM && this.slot >= 0; this.fatal = true; this.on.error?.(c, lost ? '房间散了，再开一间吧' : undefined); this.ws.close(); break; }
      default: this.on.other?.(u); // 不认得的包交给直连（牵线用）
    }
  }
  close() { this.closed = true; clearTimeout(this.rt); clearInterval(this.beat); this.ws?.close(); }
}
/** 别人的一条轨迹：收到的点按时间排好，晚一点点播；网慢就多晚一点，网好就少晚一点，变的时候慢慢变，不跳 */
export class Track {
  constructor() { this.q = []; this.lat = []; this.play = null; this.delay = 120; this.e = [0, 0, 0, 0]; this.p = null; this.tp = -1; }
  push(s, now) {
    const l = this.q.at(-1); if (l && ((s.t - l.t) | 0) <= 0) return; this.lat.push(((now - s.t) | 0)); if (this.lat.length > 50) this.lat.shift();
    const tp = s.flag >> 5; const jump = l && tp !== (l.flag >> 5); s.cut = jump; const a = this.p && !jump && this.at(this.play); this.q.push(s); if (this.q.length > 60) this.q.shift(); if (a) { const b = this.at(this.play); this.e[0] += a.x - b.x; this.e[1] += a.y - b.y; this.e[2] += a.z - b.z; this.e[3] += Math.atan2(Math.sin(a.yaw - b.yaw), Math.cos(a.yaw - b.yaw)); }
  }
  at(t) {
    const q = this.q; let i = q.length - 1; while (i > 0 && ((q[i].t - t) | 0) > 0) i--; const a = q[i], b = q[i + 1], d = ((t - a.t) | 0) / 1000;
    if (!b || d <= 0) { const h = Math.max(0, Math.min(0.22, d)), k = h - (h * h) / 0.5; return { ...a, x: a.x + a.vx * k, y: a.st === 1 || a.st === 2 ? a.y + a.vy * k : a.y, z: a.z + a.vz * k, over: d > 0.02 }; }
    if (b.cut) return a; const T = ((b.t - a.t) | 0) / 1000, s = Math.min(1, d / T), s2 = s * s, s3 = s2 * s, h0 = 2 * s3 - 3 * s2 + 1, h1 = s3 - 2 * s2 + s, h2 = -2 * s3 + 3 * s2, h3 = s3 - s2, H = T < 0.3 ? T : 0, f = (p0, v0, p1, v1) => h0 * p0 + h1 * H * v0 + h2 * p1 + h3 * H * v1, near = s < 0.5 ? a : b;
    return { ...near, x: f(a.x, a.vx, b.x, b.vx), y: f(a.y, a.vy, b.y, b.vy), z: f(a.z, a.vz, b.z, b.vz), yaw: a.yaw + Math.atan2(Math.sin(b.yaw - a.yaw), Math.cos(b.yaw - a.yaw)) * s, vx: a.vx + (b.vx - a.vx) * s, vy: a.vy + (b.vy - a.vy) * s, vz: a.vz + (b.vz - a.vz) * s };
  }
  step(dt, now) {
    if (!this.q.length) return null; const s = this.lat.slice().sort((a, b) => a - b), want = Math.max(70, Math.min(700, s[Math.floor((s.length - 1) * 0.95)] + 62)); this.delay += (want - this.delay) * (1 - Math.exp(-dt * (want > this.delay ? 2.5 : 0.35)));
    const goal = now - this.delay; if (this.play == null || Math.abs(goal - this.play) > 1200) { this.play = goal; this.e = [0, 0, 0, 0]; } else this.play += dt * 1000 * (1 + Math.max(-0.3, Math.min(0.4, (goal - this.play - dt * 1000) / 350)));
    while (this.q.length > 3 && ((this.q[1].t - this.play) | 0) < -400) this.q.shift();
    const m = this.at(this.play), tp = m.flag >> 5; if (tp !== this.tp) { this.tp = tp; this.e = [0, 0, 0, 0]; } const k = Math.exp(-9 * dt); for (let i = 0; i < 4; i++) this.e[i] *= k; m.x += this.e[0]; m.y += this.e[1]; m.z += this.e[2]; m.yaw += this.e[3]; return (this.p = m);
  }
}

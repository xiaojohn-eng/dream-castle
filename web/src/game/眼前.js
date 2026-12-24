// 进新屋快：人在哪间，就先搬哪间；图先给小一号的，家具露面以后再一张一张补清楚。先后.js 用它，这里不带三维库。
// 靠打包时出的 data/哪间.m.json、data/哪间.d.json（工具/出哪间表.mjs）。没有这张表，就照老办法排，什么都不坏。
import { 砍 } from './砍图.js';
const 层 = (y) => (y < 4.3 ? 'F1' : y < 9.6 ? 'F2' : 'RF'); // 和 世界.js 的 levelAt 一样
const 名 = (u) => { const s = String(u).split(/[?#]/)[0]; try { return decodeURIComponent(s.slice(s.lastIndexOf('/') + 1)); } catch { return s; } }, 址 = (n) => new URL(n, location.href).href, now = () => performance.now();
const 在里 = (x, y, P) => { let r = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [a, b] = P[i], [c, d] = P[j]; if (b > y !== d > y && x < ((c - a) * (y - b)) / (d - b) + a) r = !r; } return r; };
const 远 = (x, y, P) => { if (在里(x, y, P)) return 0; let d = 1e9; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [a, b] = P[i], [c, e] = P[j], l = (c - a) ** 2 + (e - b) ** 2 || 1e-9, t = Math.max(0, Math.min(1, ((x - a) * (c - a) + (y - b) * (e - b)) / l)); d = Math.min(d, Math.hypot(x - a - t * (c - a), y - b - t * (e - b))); } return d; };
const 楼面 = [0.15, 4.95, 10.35]; // 一楼、二楼、屋顶的地有多高
export const 规 = {
  糊: true, //      图先糊后清；关掉就等整张
  看: 0.125, //     隔多久看一次人在哪间（秒）
  前: 12, //        往走的方向找下一间，最远看这么多米
  补: 8, //         补清楚时同时下几张。换上去一次只换一张，不挤
  邻: 3, 邻手机: 1, // 眼前这间全齐了，隔壁先备几间（只备 世界.js 本来就要下的那几间，不多下）。手机内存小，只备一间
  光等: 2, 化: 600, // 细的光影图还要这么多秒以上才到，才先用粗的；换细的时用多少毫秒慢慢化开
  拦: 45000, //     眼前这间没全齐，别的房先不下；最多拦这么久
  留: 60000, //     提前要来的，这么久没人领就扔掉
};
const 中庭 = ['F1_HALL', 'F2_GALLERY', 'RF_PAVILION'];
export class 眼前 {
  constructor(搬, g, 表) {
    this.搬 = 搬; this.g = g; this.房 = null; this.下 = null; this.t = 9; this.号 = 0; this.补着 = 0; this.补中 = new Set(); this.待 = new Map(); this.好图 = []; this.高 = null; this.爬 = 0; this.楼 = null; this.预 = new Map(); this.账 = { 糊: 0, 清: 0, 废: 0, 退: 0, 房: {} };
    this.图 = new Map(表.图.map((q) => [q[0], { 字: q[1], 头: q[2] || 0, 砍: q[3] || 0, 外: q[4], 房: new Map() }])); this.包 = new Map(); this.文件 = new Map(); this.光 = new Map(); this.房光 = 表.光 || {}; this.废 = new Set(表.废 || []); this.别 = new Map(表.别 || []); this.假 = 表.假 ? Uint8Array.from(atob(表.假), (c) => c.charCodeAt(0)) : null; const pk = g.world.pk;
    for (const [id, [字, ...L]] of Object.entries(表.包)) { const 墙 = id.startsWith('shell_'), 房 = id.slice(id.indexOf('_') + 1), I = L.map((i) => 表.图[i][0]), u = pk.byId[id] && pk.url(pk.byId[id]); this.包.set(id, { 字, 图: I }); if (u) this.文件.set(名(u), { 房, 墙, 字 }); for (const n of I) { const m = this.图.get(n).房; m.set(房, Math.min(m.get(房) ?? 9, 墙 ? 0.1 : 0.3)); } }
    for (const [房, L] of Object.entries(this.房光)) if (房 !== 'facade') for (const [n, 字] of L) this.光.set(n, { 房, 字 }); for (const [n, [粗, 字]] of Object.entries(表.光先 || {})) { const o = this.光.get(n); if (!o) continue; this.图.set(n, { 字: o.字, 头: 字, 砍: 0, 光: 粗, 房: new Map([[o.房, 0.5]]) }); this.光.set(粗, { 房: o.房, 字, 粗: true }); } /* 电脑的光照图一张几百 KB：先用手机那张（同一次烘的，亮度一样），这间齐了再换成细的 */ this.接图(g.world.ktx2);
  }
  // ---------- 排队用的 ----------
  档(房) { return 房 === this.房 ? 4 : 房 === this.下 ? (this.房 ? 5 : 4) : 0; }
  /** 屋里的东西排第几；不是屋里的回 undefined，照老办法 */
  /** 中庭上下三层是通的，站在门厅的门洞里抬头也看得见：人在这四间时，三层的墙和光都不拦 */
  通(房) { return 中庭.includes(房) && (this.房 === 'F1_FOYER' || 中庭.includes(this.房)); }
  /** 门洞里、抬头看得见的隔壁：紧挨着的几间，中庭上下三层是通的。它们的墙先来，光紧跟着。手机上中庭三层也算；电脑站在大厅里挨着的太多，还照老次序，在二楼廊、亭里只算上下两层 */
  看得见(房) {
    if (this.搬.手机 && this.通(房)) return true;
    const L = ['F1_HALL', 'F2_GALLERY', 'RF_PAVILION'], 里 = L.includes(this.房);
    if (里 && !this.搬.手机) return this.房 !== 'F1_HALL' && L.includes(房);
    return !!this.房 && ((this.邻 || []).includes(房) || (里 && L.includes(房)));
  }
  /** 中庭三间的墙排第几。手机都提前；电脑站门厅，回廊、玻璃亭的墙跟在大厅的后头；别处照老次序 */
  墙级(房, 字) { if (this.搬.手机) return 4.15; if (this.房 === 'F1_FOYER' && !(this.邻 || []).includes(房)) return 4.755; return this.看得见(房) ? (字 < 60000 ? 4.15 : 4.75) : 5.6; }
  /** 外墙正在取、屋里的墙和家具也得等着它露面的图（屋里只当凹凸用，却给了真的）：跟着那面墙排，不落到外景那档。墙没在等就不管。要整张的后一截，级() 里 q.全 已经管了 */
  陪墙(n) {
    let v = 99; if (!this.别.has(n)) return v;
    for (const id in this.g.world.pk.pending) { const 墙 = id.startsWith('shell_'); if ((!墙 && !id.startsWith('furn_')) || this.下好(id)) continue; const 房 = id.slice(墙 ? 6 : 5), s = this.档(房); if (s) v = Math.min(v, !墙 ? s + 0.3 : 房 === this.房 ? 3.07 : s + 0.1); }
    return v;
  }
  /** 电脑：刚从门厅走进大厅，回头就看得见门厅。它的光紧跟在大厅自己的图后头，不拦；慢线先顾墙和家具 */
  回头(房) { return !this.搬.手机 && 房 === 'F1_FOYER' && this.房 === 'F1_HALL' && this.搬.速 > 2e5 && ['furn_F1_FOYER', 'shell_F1_HALL'].every((id) => this.g.world.pk.groups[id]); }
  /** 电脑：二楼回廊的楼板边，靠玻璃亭家具包里的洞口饰面盖住；回廊贴上光、它还没露面，那一圈就是黑的。站门厅：大厅的家具 6.9，它 6.905，都在回廊的光（7）前头。站回廊：自己的光（4.5）后头就是它（4.79），在换清（4.8）前头。这两处，眼前这间没全齐也不拦。它要的图几乎全和大厅、回廊合用，只多下一包 381 KB。回排第几，不归这条管的回 0 */
  盖(房) { if (this.搬.手机) return 0; if (this.房 === 'F1_FOYER') return 房 === 'F1_HALL' ? 6.9 : 房 === 'RF_PAVILION' ? 6.905 : 0; return this.房 === 'F2_GALLERY' && 房 === 'RF_PAVILION' ? 4.79 : 0; }
  级(n) {
    const 陪 = this.陪墙(n); if (陪 < 9) return 陪;
    if (/transcoder|draco/.test(n)) return 3.9;     const q = this.图.get(n.replace(/\.[01]\.seg$/, '')), 尾 = !q?.清 && !q?.全 && n.endsWith('.1.seg'); if (q?.光) { const s = Math.min(...[...q.房.keys()].map((r) => this.档(r) || 99)); return s < 99 ? s + 0.5 : 8; } /* 细的光影图：和从前一样的次序 */ if (q) { let v = 尾 ? 8.5 : 5.7; for (const [房, a] of q.房) { const s = this.档(房); if (!s && !尾 && a < 0.2 && this.通(房)) v = Math.min(v, this.搬.手机 ? 4.16 : this.墙级(房, 9e9) + 0.01); /* 墙上的图跟着墙走 */ if (!s && !尾 && a < 0.4) v = Math.min(v, this.盖(房) || 99); if (s) v = Math.min(v, 尾 ? s + 0.8 : a < 0.2 && 房 === this.房 ? 3.07 : s + (a < 0.4 && (q.头 || q.字) < 9000 ? 0.15 : a)); /* 小得很的先要：几十张加起来才几十 KB，排在最后要多等一个来回 */ } return v; }
    const p = this.文件.get(n); if (p) { const s = this.档(p.房); return s ? (p.墙 ? (p.房 === this.房 ? 3.06 : s) : s + 0.2) : p.墙 ? (this.通(p.房) ? this.墙级(p.房, p.字) : this.看得见(p.房) ? (!this.搬.手机 && p.字 < 60000 ? 4.15 : 4.75) : 5.6) : this.盖(p.房) || 7; } /* 眼前这间的墙：脚边的地到了就轮到它，隔壁的地在它后面 */ const l = this.光.get(n); if (l) { const s = this.档(l.房); return s ? s + (l.房 === this.房 && l.字 < 120000 ? 0.1 : 0.5) : this.看得见(l.房) && (this.搬.手机 || !中庭.includes(this.房)) ? (!this.搬.手机 && this.房 === 'F1_FOYER' && !this.通(l.房) ? 7.1 : 4.76) : this.回头(l.房) ? 4.81 : l.粗 || this.搬.手机 ? 5.72 : this.房 === 'F1_FOYER' && this.通(l.房) ? 7 : this.通(l.房) || (this.房 === 'F1_HALL' && l.房 === 'F1_FOYER') ? (this.房 === 'F2_GALLERY' && l.房 === 'F1_HALL' ? 7.4 : 7.5) : 8; /* 电脑。站门厅：大厅的光 4.76，回廊、玻璃亭的 7，餐厅这类看不见的 7.1。站中庭三层：别层的光 7.5（站回廊时大厅先，7.4），在家具（7）后头、别间的光（8）前头；站大厅回头看门厅，快线 4.81，慢线 7.5。 这间的光才几十 KB，墙一到就跟上，不然要暗着等家具 */ }
  }
  多大(n) { const q = this.图.get(n.replace(/\.[01]\.seg$/, '')); if (q) return n.endsWith('.0.seg') ? q.头 : n.endsWith('.1.seg') ? q.字 - q.头 : q.字; return this.文件.get(n)?.字 ?? this.光.get(n)?.字; }
  /** 屋里只当凹凸、粗糙用的图，手机电脑都画不到：给一张极小的顶着，不下 */
  假图(n) { if (!this.假 || !this.废.has(n)) return null; this.账.废++; return this.假; }
  // ---------- 人在哪间 ----------
  看(dt) {
    this.化(dt); if ((this.t += dt) < 规.看) return; this.t = 0; this.拍 = !this.拍; if (!this.启 && !this.搬.缺地()) { this.启 = true; this.解图.init?.(); } /* 解图的小工具：没有它一张图也打不开。近处的地到了马上下它 */ const g = this.g, b = g.body, w = g.world, y = 层(b.y), 找 = (x, z) => w.rooms.find((r) => r.level === y && 在里(x, -z, r.poly))?.id || null, v = Math.hypot(b.vx, b.vz); let 房 = 找(b.x, b.z), 下 = this.下 === 房 ? null : this.下;
    if (v > 0.6) { 下 = null; for (let s = 0.5; s <= 规.前 && !下; s += 0.5) { const q = 找(b.x + (b.vx / v) * s, b.z + (b.vz / v) * s); if (q !== 房) 下 = q; } }
    const 去 = (this.搬.去 = this.去哪(b)) || (this.搬.等着 && { x: this.搬.等着.x, y: this.搬.等着.y, z: this.搬.等着.z, 定: true }); /* 马上要被挪过去的地方，当眼前这间下 */ if (去) { const l = 层(去.y + 0.3); let r = null, d = 6; for (const q of w.rooms) if (q.level === l) { const e = 远(去.x, -去.z, q.poly); if (e < d) { d = e; r = q.id; } } if (r && r !== 房) { if (去.定) 下 = 房; if (去.定) 房 = r; else 下 = r; } }
    if (房 !== this.房 || 下 !== this.下) { if (房 && 房 !== this.房) (this.账.房[房] ??= { 进: now() }).到 = now(); const 新 = 房 && 房 !== this.房 && [`shell_${房}`, `furn_${房}`].some((id) => this.包.has(id) && !w.pk.groups[id] && !this.下好(id)); this.房 = 房; this.下 = 下; if (新) this.搬.让路(); this.搬.转(); }
    const 齐 = !房 || this.要齐(房), 下齐 = !下 || (齐 && this.要齐(下)); if (房) this.算邻(房); const 内 = !!房 && now() - (this.账.房[房]?.到 || 0) < 规.拦, 欠 = 内 && 齐 && this.欠清(房), 差 = 内 && (!齐 || (欠 && !this.搬.手机) || this.差着(房)); if (差 !== !!this.拦) { this.拦 = 差; this.搬.转(); } if (齐 && 下齐 && 房 && !差 && !欠 && this.搬.手机) this.备邻(); if (this.拍 || (齐 && (差 || 欠))) this.补(齐); this.扫();
  }
  /** 要换楼层了，去哪儿：电梯一动身就知道；站进电梯还没按，先当下一间。走楼梯：连着一秒都在往上（往下），就先要那一层的 */
  去哪(b) {
    const l = this.g.toys?.lift, d = b.y - (this.高 ?? b.y); this.高 = b.y; if (l?.has(b)) { this.爬 = 0; this.楼 = null; const i = l.busy ? l.to : l.near(b)?.go; return i === undefined ? null : { x: l.x + l.hx + 1.1, y: l.Y[i], z: l.z, 定: l.busy }; }
    const v = Math.abs(d) / 规.看, s = v > 0.25 && v < 5 ? Math.sign(d) : 0; this.爬 = s && s === Math.sign(this.爬) ? this.爬 + s : s; if (Math.abs(this.爬) * 规.看 >= 1) { const y = s > 0 ? 楼面.find((q) => q > b.y + 0.1) : 楼面.findLast?.((q) => q < b.y - 0.3); this.楼 = y === undefined ? null : { y, 到: now() + 2000 }; } // 蹦一下、跳一下不够一秒，不算
    if (this.楼 && (now() > this.楼.到 || Math.abs(b.y - this.楼.y) < 0.3)) this.楼 = null; return this.楼 ? { x: b.x, y: this.楼.y, z: b.z, 定: true } : null;
  }
  /** 已经下来、只是在排队拼（世界.js 的 装着），或者收在盘里等着取（冷）：线上没它的事了，别当「正在下」 */
  下好(id) { const w = this.g.world; return !!(w.装着?.has(id) || w.冷?.有?.(id)); }
  /** 这一间的墙和家具马上要；用哪些图早知道，不等包到，一起要。两包都露面了回 true */
  要齐(房) {
    const pk = this.g.world.pk; let ok = true; const 要 = []; for (const id of [`shell_${房}`, `furn_${房}`]) { const p = pk.byId[id]; if (!p || pk.groups[id] || !this.包.has(id) || this.下好(id)) continue; ok = false; if (pk.pending[id] ? this.预.has(id) : p.failAt > now() - 5000) continue; this.预.set(id, now()); 要.push(id); if (!pk.pending[id]) pk.load(id).catch(() => {}); }
    for (const id of 要) for (const n of this.包.get(id).图) { const q = this.图.get(n), 拆 = 规.糊 && q.砍; this.先拿(`data/tex/${n}${拆 ? '.0.seg' : ''}`); if (拆 && (q.清 || 房 === this.房)) this.先拿(`data/tex/${n}.1.seg`); /* 别的屋里补清过的：两截浏览器都存着，拿来拼上就行，以前会再下一遍整张。眼前这间的：后一截也跟着要，排在家具后面，露面以后马上就能换清 */ } if (要.some((id) => id.startsWith('shell_'))) for (const [n] of this.房光[房] || []) { const q = this.图.get(n); this.先拿(`data/lm/${n}`); if (q?.光 && !q.清 && 房 === this.房 && this.还要(址(`data/lm/${n}`)) > 规.光等) this.先拿(`data/lm/${q.光}`); } return ok;
  }
  /** 这间的图都下来了，只剩一张张换清。手机：线是空的，别的房可以下了，换清照旧赶着做。电脑：图多，还等它换清，只有中庭三层的墙不等 */
  欠清(房) { for (const u of this.待.keys()) if (this.图.get(名(u))?.房.has(房)) return true; return false; }
  /** 眼前这间还有件没下来吗：在排队的、在路上的 */
  差着(房) { const 我 = (j) => { const n = 名(j.url), q = this.图.get(n.replace(/\.[01]\.seg$/, '')); return q ? q.房.has(房) : (this.文件.get(n) || this.光.get(n))?.房 === 房; }; return this.搬.排.some(我) || [...this.搬.跑着].some(我); }
  /** 眼前这间没全齐：别的房只许下紧挨着的墙（从门洞看得见）、中庭三层的墙和光；家具、别的光、补清的图都等着 */
  该拦(n) { if (!this.拦) return false; const 行 = (房, 墙) => this.档(房) > 0 || (墙 && (this.邻.includes(房) || this.通(房) || (!this.搬.手机 && this.看得见(房)))), q = this.图.get(n.replace(/\.[01]\.seg$/, '')); if (q) { if (q.外) return false; for (const [房, a] of q.房) if (行(房, (a < 0.2 || this.盖(房)) && !q.光 && !n.endsWith('.1.seg'))) return false; return true; } const p = this.文件.get(n); if (p) return !行(p.房, p.墙 || this.盖(p.房)); const l = this.光.get(n); return !!l && !行(l.房, this.通(l.房) || this.回头(l.房)); }
  算邻(房) { const w = this.g.world; if (this.邻房 !== 房) { this.邻房 = 房; const a = w.rooms.find((r) => r.id === 房); this.邻 = w.rooms.filter((r) => r !== a && r.level === a.level).map((r) => [Math.min(...r.poly.map(([x, y]) => 远(x, y, a.poly)), ...a.poly.map(([x, y]) => 远(x, y, r.poly))), r.id]).filter((q) => q[0] < Math.min(3, w.T?.room || 9)).sort((p, q) => p[0] - q[0]).map((q) => q[1]); } }
  /** 隔壁几间：墙和地先到，家具跟着。人一抬脚就到，等走进去再要就晚了 */
  备邻() { let n = 0; for (const r of this.邻.slice(0, this.搬.手机 ? 规.邻手机 : 99)) if (!this.要齐(r) && ++n >= 规.邻) break; }
  先拿(n) { const u = 址(n); if (this.搬.有.has(u)) return; this.预.set(u, now()); this.搬.要(u).catch(() => {}); }
  扫() { const t = now(); if (t < (this.扫时 || 0)) return; this.扫时 = t + 5000; for (const [u, a] of this.预) { if (t - a < 规.留) continue; const q = this.搬.有.get(u); if (q && !q.完) continue; if (q) this.搬.有.delete(u); this.预.delete(u); } }
  // ---------- 图先糊后清 ----------
  接图(k) {
    const { g, 搬 } = this; this.解图 = k; const 旧 = k.load.bind(k); k.load = (url, ok, p, no) => {
      const U = 址(url), n = 名(U), q = this.图.get(n), 外头要 = (L) => L?.some((id) => g.world.pk.pending[id] && 搬.拿过.has(名(g.world.pk.url(g.world.pk.byId[id])))); /* 外墙、院子的包正在取它的图 */
      if (this.别.has(n) && this.假 && !外头要(this.别.get(n))) { this.账.废++; return k.parse(this.假.slice().buffer, ok, no); } /* 屋里只当凹凸用、外头却真用的：屋里要时也给假的 */ if (规.糊 && q?.光 && !q.清) { this.光来(U, q, 旧).then(ok, () => { this.账.退++; 旧(url, ok, p, no); }); return; } if (!规.糊 || !q?.砍) return 旧(url, ok, p, no);
      const 全 = 外头要(q.外); if (全) q.全 = true; /* 有包等着整张才露面：后一截跟头一截一起排，不当「补清」拖到最后 */ /* 外墙、院子也用的图，轮到它们下时要整张：外头叠得多，不拆 */ this.取图(U, q, 全).then(([料, 糊]) => k.parse(料, (t) => { if (糊) { this.账.糊++; t.userData.糊 = U; t.anisotropy = 1 + (++this.号 % 5000) * 1e-4; /* 各不一样，合并.js 就不会把它叠进一摞；叠了就换不动了 */ this.记图(U, t); } ok(t); }, () => { this.账.退++; 旧(url, ok, p, no); }), () => { this.账.退++; 旧(url, ok, p, no); }); /* 哪一截没了、坏了：照老办法下整张 */
    };
  }
  /** 这一件大概还要几秒：排在它前头的、路上的、它自己，除以这会儿的网速 */
  还要(U) { const 搬 = this.搬, v = 搬.速 || 2e5, 自 = [...搬.跑着].find((j) => j.q.url === U); if (自) return Math.max(自.大 || 搬.估(自), 1) > 0 ? (((自.大 || 搬.估(自)) - 自.来) * Math.max(1, 搬.跑着.size)) / v : 0; const k = this.级(名(U)) ?? 9; let n = 搬.在途(); for (const j of 搬.排) if (this.搬.级(j.q.url) <= k) n += 搬.估(j); return n / v; }
  /** 电脑的光影图：细的马上就到，就等细的；还要两秒以上，才先用粗的（同一次烘的，手机那张） */
  async 光来(U, q, 旧) {
    const 细 = this.搬.要(U).then((b) => { this.搬.有.delete(U); this.预.delete(U); return new Promise((ok, no) => this.解图.parse(b.slice(0), ok, no)); }); let 到 = null; 细.then((t) => { 到 = t; }, () => {}); const 粗址 = 址(`data/lm/${q.光}`);
    if (this.还要(U) <= 规.光等 && !this.搬.有.has(粗址)) { const t = await 细; q.清 = true; return t; }
    const 粗 = new Promise((ok, no) => 旧(粗址, ok, undefined, no)).catch(() => null), 先 = await Promise.race([细.then(() => null, () => null), 粗]); if (到 || !先 || this.还要(U) <= 规.光等 / 4) { const t = await 细; q.清 = true; if (!到 || 先) 粗.then((c) => c?.dispose()); return t; }
    const T = await (this.三 ||= import('three')); void T; this.账.糊++; 先.userData.糊 = U; this.记图(U, 先); q.补 = Infinity; /* 这张归我换，别人不用再要 */ 细.then((t) => { q.清 = true; this.化单 ||= []; this.化单.push({ U, n: t, L: null, t: 0 }); }, () => { q.补 = 0; q.光完 = true; }); return 先;
  }
  /** 细的到了：在显卡里把粗的、细的调着画进一张同样大的图，半秒多从粗调到细，再换上真的。一次只化一张。人不在那间就直接换 */
  化(dt) {
    const c = this.化单?.[0]; if (!c || !this.三) return; const R = this.g.world.renderer, P = R.properties; const 收 = () => { if (c.rt) { for (const [t, h] of c.L) P.get(t).__webglTexture = h; c.rt.dispose(); c.m.dispose(); c.片.geometry.dispose(); } this.化单.shift(); this.换(c.U, c.n); c.n.dispose(); };
    if (!c.L) { const L = (this.待.get(c.U) || []).filter((t) => P.get(t).__webglTexture); const 看得见 = this.图.get(名(c.U))?.房.has(this.房); if (!L.length || !看得见 || !this.T) { if (!this.T) { this.三.then((T) => { this.T = T; }); if (看得见 && L.length) return; } return 收(); } const T = this.T, w = c.n.image.width, h = c.n.image.height; R.initTexture(c.n); c.L = L.map((t) => [t, P.get(t).__webglTexture]);
      c.粗 = new T.Texture(); P.get(c.粗).__webglTexture = c.L[0][1]; P.get(c.粗).__webglInit = true; c.粗.version = 0; c.rt = new T.WebGLRenderTarget(w, h, { depthBuffer: false, colorSpace: T.SRGBColorSpace, minFilter: T.LinearFilter, magFilter: T.LinearFilter, generateMipmaps: false }); c.m = new T.RawShaderMaterial({ glslVersion: T.GLSL3, depthTest: false, depthWrite: false, uniforms: { a: { value: c.粗 }, b: { value: c.n }, k: { value: 0 } }, vertexShader: 'in vec3 position; out vec2 v; void main() { v = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }', fragmentShader: 'precision highp float; uniform sampler2D a, b; uniform float k; in vec2 v; out vec4 o; void main() { o = mix(texture(a, v), texture(b, v), k); }' }); const G = new T.BufferGeometry(); G.setAttribute('position', new T.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3)); c.片 = new T.Mesh(G, c.m); c.片.frustumCulled = false; c.景 = new T.Scene(); c.景.add(c.片); c.机 = new T.Camera(); }
    c.t += dt * 1000; const p = Math.min(1, c.t / 规.化); c.m.uniforms.k.value = p * p * (3 - 2 * p); const 老 = R.getRenderTarget(), 清 = R.autoClear; R.autoClear = false; R.setRenderTarget(c.rt); R.render(c.景, c.机); R.setRenderTarget(老); R.autoClear = 清; const H = P.get(c.rt.texture).__webglTexture; for (const [t] of c.L) P.get(t).__webglTexture = H; if (p >= 1) c.完 ? 收() : (c.完 = 1);
  }
  async 截(U, i) { const u = `${U}.${i}.seg`, b = await this.搬.要(u); this.搬.有.delete(u); this.预.delete(u); return new Uint8Array(b); }
  async 取图(U, q, 全) { const 头 = await this.截(U, 0); if (头.length !== q.头) throw new Error(`头一截不对 ${名(U)}`); if (q.清 || 全) return [this.拼(头, await this.截(U, 1), q), false]; /* 补过一次的，两截都在浏览器里存着 */ return [砍(头, q.砍).buffer, true]; }
  拼(a, b, q) { if (a.length + b.length !== q.字) throw new Error('两截拼不上'); const u = new Uint8Array(q.字); u.set(a); u.set(b, a.length); return u.buffer; }
  记图(U, t) { const L = this.待.get(U) || [], 抄 = t.clone; L.push(t); this.待.set(U, L); t.clone = (...a) => { const c = 抄.apply(t, a); this.记图(U, c); return c; }; /* 图在料上挪过、放大过的，三维库会抄一份来用，抄的也要换 */ /* 走远了从显卡上放掉的也留在单子上：不然走回来就一直是糊的 */ }
  /** 眼前这间都露面了才补：先补这间的，再补别的。下好的排着队，一次只换一张 */
  补(齐) {
    const h = this.好图.shift(); if (h) this.换(...h); for (let i = 0; i < 规.补 && 齐 && this.好图.length < 规.补; i++) if (!this.补一张()) return; }
  补一张() {
    let U = null, k = 9; for (const u of this.待.keys()) { const q = this.图.get(名(u)); if (q.补 > now() || this.补中.has(`${名(u)}.1.seg`)) continue; const v = this.级(`${名(u)}.1.seg`); if (v < k) { k = v; U = u; } } if (!U) return false;
    const 尾名 = `${名(U)}.1.seg`; if ((k >= 8 ? this.补中.size : [...this.补中].filter((n) => this.级(n) < 8).length) >= 规.补) return false; this.补中.add(尾名); /* 换了房间，刚离开的那间还占着位子、又排到最后：这间要补时不算它们 */
    const q = this.图.get(名(U)); q.补 = now() + 30000; this.补着++; (q.光 ? this.搬.要(U).then((b) => { this.搬.有.delete(U); return b.slice(0); }) : Promise.all([this.截(U, 0), this.截(U, 1)]).then(([a, b]) => this.拼(a, b, q))).then((b) => new Promise((ok, no) => this.解图.parse(b, ok, no))).then((t) => { q.清 = true; this.好图.push([U, t]); }, (e) => console.warn('这张没补清', 名(U), e)).finally(() => { this.补着--; this.补中.delete(尾名); }); return true;
  }
  /** 糊的那会儿，斜看写成 1 点几，只为不被叠；清的到了，要改回该有的：手机 4、电脑 8（已经更高的不动）。网址带 slant=1 就不改，和 r9 一样 */
  换(U, n) { const L = this.待.get(U) || [], 斜 = this.g.params?.slant === '1' ? 0 : this.搬.手机 ? 4 : 8; for (const t of L) { t.userData.换 = true; t.dispose(); } /* 抄的和原来的共一份料，先都放掉再换 */ for (const t of L) { t.image = { width: n.image.width, height: n.image.height }; t.mipmaps = n.mipmaps; t.format = n.format; t.type = n.type; t.minFilter = n.minFilter; if (斜) t.anisotropy = Math.max(t.anisotropy, 斜); t.needsUpdate = true; delete t.userData.换; delete t.userData.糊; } this.待.delete(U); this.账.清++; }
}

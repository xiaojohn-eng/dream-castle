// 联网的规矩：电脑、手机、机器人、服务端都用这一份。全是二进制小包，不传文字，不传人的信息。
export const VER = 1, MAXP = 8, ABC = '23456789ABCDEFGHJKMNPQRSTUVWXYZ', CODE_LEN = 6; // 去掉了 0 O 1 I L，31^6 约 8.9 亿种
export const C = { HELLO: 1, MOVE: 2, EVT: 3, OBJ: 4, PING: 5, LOOK: 6 };
export const SV = { WELCOME: 129, JOIN: 130, LEAVE: 131, MOVES: 132, EVT: 133, OBJ: 134, PONG: 135, ERR: 136 };
export const ERR = { VERSION: 1, NOROOM: 2, FULL: 3, SLOW: 4, BUSY: 5, BAD: 6, REPLACED: 7 };
export const ERR_ZH = { 1: '游戏更新了，刷新一下再来', 2: '没有这个房间，看看号码对不对', 3: '这间房满了（最多 8 人）', 4: '试得太快了，歇一分钟再来', 5: '现在人太多，等一会儿再来', 6: '连接出错了，刷新一下', 7: '你在另一个窗口打开了这间房' };
export const EV = { EMOTE: 1, SAY: 2, HIT: 3, KICK: 4 }; // 表情、固定的话、撞到谁、（自己身上的小动静）
export const OP = { CLAIM: 1, FREE: 2, SET: 3, NEAR: 4, START: 5 }; // 占位子、放开、设成几、我在门边、开动（值 = 转几秒）
// 名字从两张词表里挑，只传编号
export const NAME_A = ['爱笑的', '圆圆的', '勇敢的', '困困的', '跑得快的', '好奇的', '甜甜的', '亮晶晶的', '软软的', '蹦蹦跳的', '神气的', '慢悠悠的', '香喷喷的', '会唱歌的', '机灵的', '暖洋洋的'];
export const NAME_B = ['小云', '小鹿', '星星', '面包', '橘子', '小熊', '松果', '泡泡', '小鲸', '蘑菇', '月亮', '布丁', '小猫', '草莓', '石头', '风筝'];
export const nameOf = (a, b) => NAME_A[a % NAME_A.length] + NAME_B[b % NAME_B.length];
export const MOVE_LEN = 18;
const te = (n) => { const a = new ArrayBuffer(n); return [new DataView(a), new Uint8Array(a)]; };
const cl = (v, m) => Math.max(-m, Math.min(m, Math.round(v)));

export function hello(code, token, look) { const [v, u] = te(2 + CODE_LEN + 16 + 3); v.setUint8(0, C.HELLO); v.setUint8(1, VER); for (let i = 0; i < CODE_LEN; i++) u[2 + i] = code ? code.charCodeAt(i) : 0; if (token) u.set(token, 2 + CODE_LEN); u.set(look, 2 + CODE_LEN + 16); return u; }
/** 动作包 19 字节：时间、位置（5 毫米一格）、朝向、速度、状态、动作、旗子 */
export function move(m) { const [v, u] = te(1 + MOVE_LEN); v.setUint8(0, C.MOVE); v.setUint32(1, m.t >>> 0, true); v.setInt16(5, cl(m.x * 200, 32767), true); v.setInt16(7, cl(m.y * 200, 32767), true); v.setInt16(9, cl(m.z * 200, 32767), true); v.setInt16(11, cl(Math.atan2(Math.sin(m.yaw), Math.cos(m.yaw)) * 10000, 32767), true); v.setInt8(13, cl(m.vx * 5, 127)); v.setInt8(14, cl(m.vy * 5, 127)); v.setInt8(15, cl(m.vz * 5, 127)); v.setUint8(16, m.st); v.setUint8(17, m.act); v.setUint8(18, m.flag); return u; }
export function readMove(v, o) { return { t: v.getUint32(o, true), x: v.getInt16(o + 4, true) / 200, y: v.getInt16(o + 6, true) / 200, z: v.getInt16(o + 8, true) / 200, yaw: v.getInt16(o + 10, true) / 10000, vx: v.getInt8(o + 12) / 5, vy: v.getInt8(o + 13) / 5, vz: v.getInt8(o + 14) / 5, st: v.getUint8(o + 15), act: v.getUint8(o + 16), flag: v.getUint8(o + 17) }; }
export const evt = (k, ...a) => Uint8Array.from([C.EVT, k, ...a.map((x) => x & 255)]);
export const hit = (slot, nx, nz, p) => evt(EV.HIT, slot, cl(nx * 120, 127), cl(nz * 120, 127), Math.min(255, p * 100));
export function obj(id, op, val = 0, data) { const [v, u] = te(5 + (data ? 8 : 0)); v.setUint8(0, C.OBJ); v.setUint16(1, id, true); v.setUint8(3, op); v.setUint8(4, val); if (data) { v.setInt16(5, cl(data[0] * 200, 32767), true); v.setInt16(7, cl(data[1] * 200, 32767), true); v.setInt16(9, cl(data[2] * 200, 32767), true); v.setInt16(11, cl((data[3] || 0) * 10000, 32767), true); } return u; }
export function ping(t) { const [v, u] = te(5); v.setUint8(0, C.PING); v.setUint32(1, t >>> 0, true); return u; }
export const look = (l) => Uint8Array.from([C.LOOK, ...l]);
// 物件状态 18 字节：号 u16、主人 u8（255 没人）、值 u8、在旁边的人 u8（一人一位）、时间 u32、位置 i16×3+朝向 i16、有没有位置 u8
export const OBJ_LEN = 18;
export function putObj(v, o, q) { v.setUint16(o, q.id, true); v.setUint8(o + 2, q.owner); v.setUint8(o + 3, q.val); v.setUint8(o + 4, q.near); v.setUint32(o + 5, q.t >>> 0, true); for (let i = 0; i < 4; i++) v.setInt16(o + 9 + i * 2, q.pos ? q.pos[i] : 0, true); v.setUint8(o + 17, q.pos ? 1 : 0); }
export function readObj(v, o) { return { id: v.getUint16(o, true), owner: v.getUint8(o + 2), val: v.getUint8(o + 3), near: v.getUint8(o + 4), t: v.getUint32(o + 5, true), pos: v.getUint8(o + 17) ? [v.getInt16(o + 9, true) / 200, v.getInt16(o + 11, true) / 200, v.getInt16(o + 13, true) / 200, v.getInt16(o + 15, true) / 10000] : null }; }
export const cleanCode = (s) => { const c = String(s || '').toUpperCase().replace(/[^0-9A-Z]/g, '').slice(0, CODE_LEN); return c.length === CODE_LEN && [...c].every((x) => ABC.includes(x)) ? c : null; };

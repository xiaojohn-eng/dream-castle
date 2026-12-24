// 锁门、请人出去：服务端和网页都用这一份。开房那位（来得最早的）管门；锁上以后，只有锁门那会儿在房里的人（带凭证）回得来。他的位子没了，管门号就是 255：谁也动不了门，等他回来。
// 网页说：[7, 锁不锁]、[8, 请几号出去]；服务端说：[145, 几号管门, 锁没锁]。旧服务端不会说 145，网页就不显示这两样
export const LOCK = 7, OUT = 8, DOOR = 145, SHUT = 8, ASKED = 9, NOHOST = 255; // 后两个是出错号：门锁着、被请出去了
/** 接到联网上：先看是不是门的事，别的照旧 */
export function door(net, f) { const read = net.read; net.read = function (buf) { const u = new Uint8Array(buf); if (u[0] === DOOR && u.length === 3) { f({ host: u[1], lock: !!u[2] }); return; } read.call(this, buf); }; }

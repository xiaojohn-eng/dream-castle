// 捉迷藏里数数的人：转身对着最近的墙或柱子，低一点头，两只手捂住眼睛。只看 玩法-捉迷藏.js 的状态，不改它。排在它后面。
import * as THREE from 'three';
import { S } from './身体.js';
const V = () => new THREE.Vector3(), P = V(), F = V(), X = V(), Q = new THREE.Quaternion(), W = new THREE.Quaternion(), EYES = new WeakMap(), wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
/** 眼睛在头那根骨头里的哪儿：从眼睛那件的外框读，换了人不用改 */
function eyes(av) {
  let e = EYES.get(av.model); if (e) return e; e = {}; for (const m of av.meshes || []) { const s = /眼.*左|eye.*(_l|left)/i.test(m.name) ? 'L' : /眼.*右|eye.*(_r|right)/i.test(m.name) ? 'R' : ''; if (!s || !m.isSkinnedMesh) continue; const i = m.skeleton.bones.indexOf(av.b.head); if (i < 0) continue; m.geometry.boundingBox || m.geometry.computeBoundingBox(); e[s] = m.geometry.boundingBox.getCenter(V()).applyMatrix4(m.bindMatrix).applyMatrix4(m.skeleton.boneInverses[i]); }
  e.L ||= V().set(0.048, 0.146, 0.135); e.R ||= V().set(-0.048, 0.146, 0.135); // 进游戏时几件并成一件，找不到眼睛就用这个：六个人量过，最多差 1 厘米
  EYES.set(av.model, e); return e;
}
export const 数数 = () => {
  let g, to = null; const w = new Map(), bent = [];
  /** 四周最近的墙或柱子朝哪边。一圈都没有就不转 */
  const wall = (b) => { let best = 14, yaw = null; for (let i = 0; i < 32; i++) { const a = (i / 32) * Math.PI * 2, h = g.col.ray({ x: b.x, y: b.y + 0.9, z: b.z }, { x: Math.sin(a), y: 0, z: Math.cos(a) }, best, true), d = typeof h === 'number' ? h : h?.d ?? h?.distance; if (d < best) { best = d; yaw = a; } } return yaw; };
  const on = (s) => { const H = g.furni; return !!(H?.on && H.ph === '藏' && H.role(s) === '找'); };
  return {
    init(x) { g = x; },
    view(m, dt) {
      for (const [b, q] of bent) b.quaternion.copy(q); bent.length = 0; const b = g.body;
      if (!g.furni || !on(g.furni.me) || g.play?.f || b.st !== S.GROUND) { to = null; return; } if (to === null) to = wall(b) ?? b.yaw; b.yaw = b.pyaw = m.yaw = wrap(b.yaw + wrap(to - b.yaw) * Math.min(1, dt * 7));
    },
    frame(dt) {
      const H = g.net?.hold; if (!H?.arm || !g.furni) return;
      for (let s = 0; s < 8; s++) {
        const av = H.av(s), go = av?.ready && av.b?.head && on(s) && (s !== H.me || !g.play?.f), k = Math.max(0, Math.min(1, (w.get(s) || 0) + (go ? dt * 3 : -dt * 5))); w.set(s, k); if (!k || !av?.ready || !av.b?.head) continue; const e = eyes(av), h = av.b.head, z = k * k * (3 - 2 * k);
        bent.push([h, h.quaternion.clone()]); F.set(0, 0, 1).applyQuaternion(av.g.getWorldQuaternion(Q)); X.set(1, 0, 0).applyQuaternion(Q); h.parent.getWorldQuaternion(W); X.applyQuaternion(W.invert()); h.quaternion.premultiply(Q.setFromAxisAngle(X.normalize(), 0.3 * z)); h.updateWorldMatrix(true, true); // 低头
        for (const q of ['L', 'R']) { const a = H.arm(s, q); if (!a.ok || !e[q]) continue; a.undo(); a.look(); P.copy(e[q]); P.x += q === 'L' ? 0.01 : -0.01; P.y += 0.035; P.applyMatrix4(h.matrixWorld).addScaledVector(F, 0.05); /* 手心在手的下半截，抬高一点才盖得住眼睛 */ this.far = P.distanceTo(a.S) / a.r; if (this.far < 1.5) a.to(P, z); } // 够不着的人只低头
      }
    },
  };
};

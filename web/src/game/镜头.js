// 第三人称镜头：跟在身后，能拖着转；中间有墙就拉近；上楼梯时高低慢慢跟，不颠。
import * as THREE from 'three';
import { FEEL } from './手感.js'; import { GAP } from './透.js';
const D = new THREE.Vector3(), O = new THREE.Vector3(), R = new THREE.Vector3(), U = new THREE.Vector3(), Q = new THREE.Vector3();
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const TOWER = 1.2, TLEAST = 0.55; // 石头塔里：最远退到身后 1.2 米，最近 0.55 米；不退进墙里
const LEAST = 1.5; // 离小人最近也有这么远：小屋子里、背贴着墙时，镜头宁可退进墙里（墙在小人四周变半透），也别贴到看不见自己
export class ChaseCam {
  constructor(cam, world, F = FEEL) { this.c = cam; this.w = world; this.F = F; this.yaw = 0; this.pitch = F.camPitch; this.dist = F.camDist; this.want = F.camDist; this.zoom = 1; this.y = 0; this.p = new THREE.Vector3(); this.idle = 9; this.shake = 0; this.near = 1; this.fov = F.camFov; this.lift = 0; this.eye = 0.8; this.in = 0; this.tight = false; this.tk = 0; this.car = false; }
  snap(b, yaw = b.yaw) { this.yaw = yaw + Math.PI; this.p.set(b.x, b.y, b.z); this.y = b.y; }
  look(dx, dy, k) { this.yaw = wrap(this.yaw - dx * k); this.pitch = Math.max(this.F.camMinPitch, Math.min(this.F.camMaxPitch, this.pitch + dy * k)); this.idle = 0; }
  /** 屏幕上的方向 → 世界方向（镜头在身后，往上推就是往远处走） */
  dir(mx, my) { const s = Math.sin(this.yaw), c = Math.cos(this.yaw); return [-s * my + c * mx, -c * my - s * mx]; }
  update(dt, b, pos, inside, fast) {
    const F = this.F; this.idle += dt; const k = 1 - Math.exp(-F.camSmooth * dt), T = this.tight && !this.ride, least = T ? TLEAST : LEAST; this.tk += ((T ? 1 : 0) - this.tk) * (1 - Math.exp(-9 * dt)); // tk：塔里不用把墙变透，镜头本来就在墙这边
    this.p.x += (pos.x - this.p.x) * Math.min(1, k * 1.6); this.p.z += (pos.z - this.p.z) * Math.min(1, k * 1.6); const dy = pos.y - this.y, ky = Math.abs(dy) > 1.2 ? 18 : F.camYSmooth; this.y += dy * (1 - Math.exp(-ky * dt));
    if (this.idle > (T ? 0.35 : F.camFollowDelay) && b.speed > (T ? 0.5 : 1.5) && b.st !== 8) { const off = wrap(b.yaw + Math.PI - this.yaw), a = Math.abs(off); if (a < 2.5) this.yaw = wrap(this.yaw + off * (1 - Math.exp(-(T ? (b.rail ? 9 : 3) : F.camFollow) * dt)) * Math.min(1, a / 0.35)); const want = F.camPitch; this.pitch += (want - this.pitch) * (1 - Math.exp(-0.5 * dt)); }
    O.set(this.p.x, this.y + this.eye + F.camOverEye, this.p.z); // 眼睛多高由人的骨架说了算：高个子、矮个子，镜头自己跟着
    if (this.ride) { this.rode = 1.6; GAP.value = this.car ? 3.2 : 0.33; /* 坐车：离人 3.2 米以内的（就是这辆车）不挖洞，树和屋顶照旧让开 */ // 坐车：跟在车后上方，坡陡就跟着低头抬头；架子挡住也不躲，只防钻地。side：从旁边看（木马从外圈往里看）；eyes：镜头放到自己眼睛这儿（座面上多高），往外看（摩天轮的笼子）
      if (this.idle > 0.8) { this.yaw = wrap(this.yaw + wrap(this.ride.yaw + Math.PI + (this.ride.side || 0) - this.yaw) * (1 - Math.exp(-3.2 * dt))); this.pitch += ((this.ride.roof ? 0.06 : this.ride.pitch - this.ride.slope * 0.55) - this.pitch) * (1 - Math.exp(-2.4 * dt)); } this.y = pos.y; this.p.set(pos.x, pos.y, pos.z); const c = Math.cos(this.pitch); D.set(Math.sin(this.yaw) * c, Math.sin(this.pitch), Math.cos(this.yaw) * c); O.set(pos.x, pos.y + (this.ride.eyes || this.eye + F.camOverEye + 0.08), pos.z); this.dist += ((this.ride.roof ? 4.4 : this.ride.dist) * this.zoom - this.dist) * (1 - Math.exp(-3 * dt)); this.c.position.copy(O).addScaledVector(D, this.dist); this.c.position.y = Math.max(0.45, this.c.position.y); this.c.lookAt(O); this.fov += (62 - this.fov) * (1 - Math.exp(-2 * dt)); this.c.fov = this.fov; this.c.updateProjectionMatrix(); this.near = this.ride.eyes ? Math.max(0, Math.min(1, (this.dist - 0.8) / 0.8)) : 1; /* 用自己眼睛看的：靠近时自己淡掉，不挡风景 */ return; }
    if (this.rode > 0) { this.rode -= dt; if (this.idle > 0.3 && this.pitch < F.camPitch) this.pitch += (F.camPitch - this.pitch) * (1 - Math.exp(-3.5 * dt)); } // 刚下车：坐着时镜头压得低，慢慢抬回平常高；手指一碰就让开
    const top = T ? TOWER : (inside ? F.camDistIn : F.camDist) * this.zoom; this.want += (top - this.want) * (1 - Math.exp(-(T ? 7 : 3) * dt));
    // 看这个角度能退多远：五根线，最近的说了算
    const far = (pitch) => { const c = Math.cos(pitch); D.set(Math.sin(this.yaw) * c, Math.sin(pitch), Math.cos(this.yaw) * c); R.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw)); U.crossVectors(D, R); let d = this.w.ray(O, D, this.want + F.camRadius, true) - F.camRadius; for (const [a, b2] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) { Q.copy(O).addScaledVector(R, a * 0.16).addScaledVector(U, b2 * 0.12); d = Math.min(d, this.w.ray(Q, D, this.want + F.camRadius, true) - F.camRadius * 0.6); } return Math.max(0.35, d); };
    // 身后有墙顶住：往上抬着看，别贴到背上。挑「退得远」和「抬得少」最划算的角度
    let best = -1e9, L = 0; for (let i = 0; i < 6; i++) { const l = i * 0.17; if (this.pitch + l > F.camMaxPitch) break; const d0 = Math.max(least, far(this.pitch + l)), sc = Math.min(d0, this.want) - l * 1.5 - Math.max(0, this.pitch + l - 0.56) * 5 - Math.abs(l - this.lift) * 0.35; /* 抬过三十来度就很不划算：宁可靠近一点，别让一屏全是地板 */ if (sc > best + 0.02) { best = sc; L = l; } if (i === 0 && d0 > this.want * 0.86) break; }
    this.lift += (L - this.lift) * (1 - Math.exp(-(L > this.lift ? 5 : 1.6) * dt)); const d1 = far(this.pitch + this.lift), d = Math.max(least, d1); this.in += ((!T && d1 < LEAST - 0.05 ? 1 : 0) - this.in) * (1 - Math.exp(-8 * dt)); GAP.value = 0.33 - 0.05 * this.in; /* 贴着小人的门板、墙也去掉一个洞 */
    this.dist = d < this.dist ? this.dist + (d - this.dist) * (1 - Math.exp(-40 * dt)) : this.dist + Math.min(d - this.dist, (F.camOut + this.dist * 0.6) * dt); if (this.dist > d + 0.35) this.dist = d + 0.35; if (this.dist > d) this.dist = Math.max(d, this.dist - 6 * dt);
    this.c.position.copy(O).addScaledVector(D, this.dist); this.shake *= Math.exp(-9 * dt); if (this.shake > 0.002) { this.c.position.x += (Math.random() - 0.5) * this.shake; this.c.position.y += (Math.random() - 0.5) * this.shake; }
    O.y += this.dist < 1.2 ? 0.1 : 0; this.c.lookAt(O); const f = T ? 66 : fast ? F.camFovRun : F.camFov; this.fov += (f - this.fov) * (1 - Math.exp(-4 * dt)); if (Math.abs(this.c.fov - this.fov) > 0.05) { this.c.fov = this.fov; this.c.updateProjectionMatrix(); }
    this.near = Math.max(0, Math.min(1, (this.dist - 0.5) / 0.6)); // 贴得太近时自己变淡
  }
}

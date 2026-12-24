// 会转的设施（数据约定 v3）：旋转木马、摩天轮、咖啡杯、风车。只读 scene.json 的 anim.spins。
// 正负按右手定则：轴朝上时，从天上往下看，逆时针为正。项目坐标到 three 只是整体转了个身，正负不变。
// 每个节点记下刚加载时的位置，每帧从那里重新算，不累加，所以转多久都不会跑偏。
// 不读节点自己的原点：压缩会把它挪走。吊轴点用 spins[].pos（合包时、压缩前记下的原点）。
import * as THREE from 'three';
import { P } from './coords.js';

const AXIS = { x: P(1, 0, 0), y: P(0, 1, 0), z: P(0, 0, 1) };
const TAU = Math.PI * 2;
export const FAR_STOP = 130, FAR_GO = 120; // 镜头离设施多少米：远于 130 停，近到 120 再转（中间不来回跳）
export const MAX_REACH = 15;               // 件离转轴超过 15 米，当中心写错，不转
export const AXLE_SLACK = 1;               // 座舱吊轴点离座舱超过 1 米，当原点没放对，改用座舱顶上正中

const num = (v) => typeof v === 'number' && Number.isFinite(v);
const vec3 = (a) => Array.isArray(a) && a.length === 3 && a.every(num);

/** 一条 spin 写得对不对：对就返回空串，不对返回原因 */
export function spinProblem(d) {
  if (!d?.node) return '没有节点名';
  if (!vec3(d.x_spin_center)) return '中心不是三个数';
  if (!AXIS[d.x_spin_axis]) return '轴不是 x、y、z';
  if (!num(d.x_rpm)) return '转速不是数';
  return '';
}
/** 同一台设备：有 x_spin_group 就认它，没有就按中心、轴、转速归到一起 */
export const groupKey = (d) => d.x_spin_group || `${d.x_spin_center.map((v) => v.toFixed(2)).join(',')}|${d.x_spin_axis}|${d.x_rpm}`;

export class Spins {
  constructor(viewer, list, find) {
    this.v = viewer; this.find = find; this.groups = new Map(); this.done = new Set(); this.warned = [];
    this.todo = Array.isArray(list) ? list.slice() : [];
    this.calm = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)') || { matches: false };
  }
  warn(msg) { this.warned.push(msg); console.warn('会转的设施：' + msg); }

  /** 每个包到了调一次；一件写错只停这一件，别的照转 */
  bind() {
    if (!this.todo.length) return;
    this.todo = this.todo.filter((d) => {
      const bad = spinProblem(d);
      if (bad) { this.warn(`${d?.node || '?'} ${bad}，不转`); return false; }
      const n = this.find(d.node) || this.find(THREE.PropertyBinding.sanitizeNodeName(d.node));
      if (!n) return true; // 它的包还没到
      if (!this.done.has(n)) { this.done.add(n); this.add(n, d); }
      return false;
    });
  }
  add(node, d) {
    node.updateWorldMatrix(true, true);
    const c = P(...d.x_spin_center), u = AXIS[d.x_spin_axis];
    const box = new THREE.Box3().setFromObject(node);
    if (box.isEmpty()) { this.warn(`${d.node} 是空的，不转`); return; }
    const off = box.clampPoint(c, new THREE.Vector3()).sub(c); // 只看离转轴多远，沿轴差多少不要紧
    off.addScaledVector(u, -off.dot(u));
    if (off.length() > MAX_REACH) { this.warn(`${d.node} 离转轴 ${off.length().toFixed(1)} 米，中心多半写错，不转`); return; }
    let arm = null;
    if (d.x_upright === true) {
      let a = vec3(d.pos) ? P(...d.pos) : null;
      if (!a || box.distanceToPoint(a) > AXLE_SLACK) {
        const m = box.getCenter(new THREE.Vector3()); a = new THREE.Vector3(m.x, box.max.y, m.z);
        this.warn(`${d.node} 原点不在吊轴上，先用顶上正中代替`);
      }
      arm = a.sub(c);
    }
    const key = groupKey(d);
    let g = this.groups.get(key);
    if (!g) { g = { key, center: c, rpm: d.x_rpm, t: 0, run: false, items: [] }; this.groups.set(key, g); }
    else if (g.rpm !== d.x_rpm) this.warn(`${d.node} 的转速 ${d.x_rpm} 和同组的 ${g.rpm} 不一样，照同组的转`);
    g.items.push({
      node, name: d.node, c, u, arm, m0: node.matrixWorld.clone(),
      inv: node.parent ? node.parent.matrixWorld.clone().invert() : new THREE.Matrix4(),
      bob: num(d.x_bob_m) ? d.x_bob_m / 2 : 0, T: num(d.x_bob_period_s) && d.x_bob_period_s > 0 ? d.x_bob_period_s : 3, ph: (num(d.x_phase_deg) ? d.x_phase_deg : 0) * Math.PI / 180,
    });
  }
  update(dt) {
    if (this.calm.matches || !this.groups.size) return; // 系统开了「减少动态效果」：停在原样
    const cam = this.v.camera?.position;
    for (const g of this.groups.values()) {
      if (cam) { const far = cam.distanceTo(g.center); g.run = far < (g.run ? FAR_STOP : FAR_GO); } else g.run = true;
      if (!g.run) continue;
      g.t += dt;
      this.pose(g);
    }
  }
  pose(g) {
    const a = ((g.t * g.rpm) / 60 % 1) * TAU;
    for (const it of g.items) {
      _q.setFromAxisAngle(it.u, a);
      if (it.arm) _m.makeTranslation(_v.copy(it.arm).applyQuaternion(_q).sub(it.arm)); // 位置跟着转，自己不歪
      else { _v.copy(it.c).applyQuaternion(_q); _m.makeRotationFromQuaternion(_q).setPosition(it.c.x - _v.x, it.c.y - _v.y, it.c.z - _v.z); }
      if (it.bob) _m.elements[13] += it.bob * Math.sin((g.t / it.T) * TAU + it.ph); // 上下总行程的一半，沿项目 z
      _m.multiply(it.m0).premultiply(it.inv).decompose(it.node.position, it.node.quaternion, it.node.scale);
    }
  }
  dispose() { this.groups.clear(); this.todo = []; }
}
const _q = new THREE.Quaternion(), _v = new THREE.Vector3(), _m = new THREE.Matrix4();

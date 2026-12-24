// 第一人称漫游：电脑 WASD/方向键 + 鼠标拖动看；手机左下摇杆走 + 拖动屏幕看。
// 碰撞：胶囊体对碰撞网格（three-mesh-bvh 的 shapecast），做法同 three-mesh-bvh 的角色移动示例。
// 数据约定 v2 的碰撞版分几片（室外、每层一片），按需下，所以碰撞体是一个数组；一片都没到时不加重力，免得掉下去。
import * as THREE from 'three';

const UP = new THREE.Vector3(0, 1, 0);

export class Walker {
  constructor(camera, dom, joyEl) {
    this.camera = camera; this.dom = dom; this.joyEl = joyEl;
    this.colliders = []; this.enabled = false; this.frozen = false;
    this.feet = new THREE.Vector3(); this.vel = new THREE.Vector3();
    this.yaw = 0; this.pitch = 0; this.radius = 0.3; this.eye = 1.6; this.speed = 2.4; this.run = 1;
    this.keys = new Set(); this.joy = { x: 0, y: 0 }; this.onGround = false; this.platform = null;
    this.seg = new THREE.Line3(); this.box = new THREE.Box3(); this.v1 = new THREE.Vector3(); this.v2 = new THREE.Vector3();
    this._bind();
  }
  /** 收一个网格或一组网格（各自带 geometry.boundsTree） */
  setCollider(m) { this.colliders = [].concat(m || []).filter((x) => x?.geometry?.boundsTree); }
  _bind() {
    this.onKey = (e) => {
      if (!this.enabled || e.target.closest?.('input,textarea')) return;
      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'shift', 'q', 'e'].includes(k)) {
        if (e.type === 'keydown') this.keys.add(k); else this.keys.delete(k);
        e.preventDefault();
      }
    };
    window.addEventListener('keydown', this.onKey); window.addEventListener('keyup', this.onKey);
    this.drag = null;
    this.onDown = (e) => { if (!this.enabled) return; this.drag = { id: e.pointerId, x: e.clientX, y: e.clientY }; this.dom.setPointerCapture?.(e.pointerId); };
    this.onMove = (e) => {
      if (!this.enabled || !this.drag || this.drag.id !== e.pointerId) return;
      const k = e.pointerType === 'touch' ? 0.0045 : 0.0032;
      this.yaw -= (e.clientX - this.drag.x) * k; this.pitch = Math.max(-1.3, Math.min(1.3, this.pitch - (e.clientY - this.drag.y) * k));
      this.drag.x = e.clientX; this.drag.y = e.clientY;
    };
    this.onUp = (e) => { if (this.drag?.id === e.pointerId) this.drag = null; };
    this.dom.addEventListener('pointerdown', this.onDown); this.dom.addEventListener('pointermove', this.onMove);
    this.dom.addEventListener('pointerup', this.onUp); this.dom.addEventListener('pointercancel', this.onUp);
    // 摇杆
    const j = this.joyEl, knob = j?.querySelector('i');
    let jid = null, jc = null;
    const jmove = (e) => {
      if (e.pointerId !== jid) return;
      const dx = e.clientX - jc.x, dy = e.clientY - jc.y, r = 46, d = Math.min(r, Math.hypot(dx, dy)), a = Math.atan2(dy, dx);
      this.joy.x = (Math.cos(a) * d) / r; this.joy.y = (Math.sin(a) * d) / r;
      knob.style.transform = `translate(${Math.cos(a) * d}px, ${Math.sin(a) * d}px)`;
      e.preventDefault();
    };
    const jup = (e) => { if (e.pointerId !== jid) return; jid = null; this.joy.x = this.joy.y = 0; knob.style.transform = ''; };
    if (j) {
      j.addEventListener('pointerdown', (e) => { e.stopPropagation(); jid = e.pointerId; const r = j.getBoundingClientRect(); jc = { x: r.left + r.width / 2, y: r.top + r.height / 2 }; j.setPointerCapture(e.pointerId); jmove(e); });
      j.addEventListener('pointermove', jmove); j.addEventListener('pointerup', jup); j.addEventListener('pointercancel', jup);
    }
  }
  start(feet, headingRad) {
    this.feet.copy(feet); this.vel.set(0, 0, 0); this.yaw = headingRad; this.pitch = -0.05; this.enabled = true; this.frozen = false; this.startPos = feet.clone();
    this.applyCamera();
  }
  stop() { this.enabled = false; this.keys.clear(); this.joy.x = this.joy.y = 0; this.drag = null; }
  applyCamera() {
    this.camera.position.set(this.feet.x, this.feet.y + this.eye, this.feet.z);
    this.camera.rotation.set(this.pitch, this.yaw, 0, 'YXZ');
  }
  update(dt) {
    if (!this.enabled) return;
    dt = Math.min(dt, 0.05);
    const k = this.keys;
    if (k.has('arrowleft') || k.has('q')) this.yaw += dt * 1.8;
    if (k.has('arrowright') || k.has('e')) this.yaw -= dt * 1.8;
    if (this.frozen) { this.applyCamera(); return; }
    let fx = (k.has('w') || k.has('arrowup') ? 1 : 0) - (k.has('s') || k.has('arrowdown') ? 1 : 0) - this.joy.y;
    let sx = (k.has('d') ? 1 : 0) - (k.has('a') ? 1 : 0) + this.joy.x;
    const len = Math.hypot(fx, sx); if (len > 1) { fx /= len; sx /= len; }
    const sp = this.speed * (k.has('shift') ? 2 : 1);
    const fwd = this.v1.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw)), right = this.v2.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const move = new THREE.Vector3().addScaledVector(fwd, fx * sp * dt).addScaledVector(right, sx * sp * dt);
    const solid = this.colliders.length > 0;
    this.vel.y += this.onGround || !solid ? 0 : -9.8 * 2 * dt;
    this.feet.add(move); this.feet.y += this.vel.y * dt;
    // 电梯轿厢这种会动的平台：踩在上面就跟着走
    const pf = this.platform?.(this.feet);
    if (pf != null && this.feet.y < pf + 0.4 && this.feet.y > pf - 1.2) { this.feet.y = pf; this.vel.y = 0; }
    if (solid) this.collide(dt);
    if (pf != null && this.feet.y < pf + 0.4 && this.feet.y > pf - 1.2) { this.feet.y = pf; this.vel.y = 0; this.onGround = true; }
    if (this.feet.y < -30) { this.feet.copy(this.startPos); this.vel.set(0, 0, 0); }
    this.applyCamera();
  }
  collide(dt) {
    const r = this.radius, seg = this.seg, box = this.box;
    seg.start.set(this.feet.x, this.feet.y + r, this.feet.z);
    seg.end.set(this.feet.x, this.feet.y + this.eye + 0.1 - r, this.feet.z);
    box.makeEmpty(); box.expandByPoint(seg.start); box.expandByPoint(seg.end); box.min.addScalar(-r); box.max.addScalar(r);
    const tri = new THREE.Vector3(), cap = new THREE.Vector3(), dir = new THREE.Vector3();
    for (const col of this.colliders) {
      col.geometry.boundsTree.shapecast({
        intersectsBounds: (b) => b.intersectsBox(box),
        intersectsTriangle: (t) => {
          const d = t.closestPointToSegment(seg, tri, cap);
          if (d < r) { const depth = r - d; dir.subVectors(cap, tri).normalize(); seg.start.addScaledVector(dir, depth); seg.end.addScaledVector(dir, depth); }
        },
      });
    }
    const nf = new THREE.Vector3(seg.start.x, seg.start.y - r, seg.start.z);
    const delta = nf.sub(this.feet);
    this.onGround = delta.y > Math.abs(dt * this.vel.y * 0.25) || (delta.y > 0 && this.vel.y <= 0);
    const off = Math.max(0, delta.length() - 1e-5);
    delta.normalize().multiplyScalar(off);
    this.feet.add(delta);
    if (this.onGround) this.vel.y = 0;
    else { delta.normalize(); this.vel.addScaledVector(delta, -delta.dot(this.vel)); }
    // 贴地：小台阶和下坡时不悬空
    if (!this.onGround && this.vel.y <= 0) {
      const ray = new THREE.Raycaster(new THREE.Vector3(this.feet.x, this.feet.y + 0.5, this.feet.z), new THREE.Vector3(0, -1, 0), 0, 0.85);
      ray.firstHitOnly = true;
      const hit = ray.intersectObjects(this.colliders, false).sort((a, b) => a.distance - b.distance)[0];
      if (hit && hit.face && hit.face.normal.y > 0.5) { this.feet.y = hit.point.y; this.vel.y = 0; this.onGround = true; }
    }
  }
  headingDeg() { return (-this.yaw * 180) / Math.PI; }
  dispose() {
    window.removeEventListener('keydown', this.onKey); window.removeEventListener('keyup', this.onKey);
    this.dom.removeEventListener('pointerdown', this.onDown); this.dom.removeEventListener('pointermove', this.onMove);
    this.dom.removeEventListener('pointerup', this.onUp); this.dom.removeEventListener('pointercancel', this.onUp);
  }
}
void UP;

// 走近时脚边的草叶（第 5 版，只在「标准」「精细」开）：先从正上方照一张「哪里是草、多高」的底图，草叶只长在草坪上，跟着镜头走。
import * as THREE from 'three';

const S = 26, B = [-131, -141, 262, 262]; // 草叶铺多大一块（米）；底图罩住的范围（three 的 x0、z0、宽、深）

export class NearGrass {
  constructor(look) {
    this.look = look; this.dirty = true; this.U = { uMask: { value: null }, uPatch: { value: new THREE.Vector4(0, 0, S, 0) }, uBox: { value: new THREE.Vector4(...B) } };
    this.flat = (g) => new THREE.ShaderMaterial({ side: THREE.DoubleSide, fog: false, toneMapped: false, vertexShader: 'varying float vY; void main(){ vec4 p = vec4(position, 1.0);\n#ifdef USE_INSTANCING\n p = instanceMatrix * p;\n#endif\n p = modelMatrix * p; vY = p.y; gl_Position = projectionMatrix * viewMatrix * p; }', fragmentShader: `varying float vY; void main(){ gl_FragColor = vec4(${g.toFixed(1)}, vY, 0.0, 1.0); }` });
  }
  build() {
    const n = 21000, k = 4, pos = [], tip = [], off = new Float32Array(n * 4); let s = 9; const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < k; i++) { const a = r() * 6.28, w = 0.0045 + r() * 0.004, h = 0.6 + r() * 0.5, l = 0.25 + r() * 0.5, ox = (r() - 0.5) * 0.05, oz = (r() - 0.5) * 0.05, c = Math.cos(a), d = Math.sin(a); pos.push(ox - d * w, 0, oz + c * w, ox + d * w, 0, oz - c * w, ox + c * 0.03 * l, h * 0.055, oz + d * 0.03 * l); tip.push(0, 0, 1); }
    for (let i = 0; i < n; i++) off.set([r() * S, r() * S, r() * 6.28, 0.65 + r() * 0.75], i * 4);
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('aTip', new THREE.Float32BufferAttribute(tip, 1));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(pos.map((_, i) => (i % 3 === 1 ? 1 : 0)), 3)); g.setAttribute('aO', new THREE.InstancedBufferAttribute(off, 4)); g.instanceCount = n;
    const m = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, roughness: 0.85 }); m.name = '草叶';
    this.look.take(m, 'blade'); const own = m.onBeforeCompile;
    m.onBeforeCompile = (sh, rr) => {
      own(sh, rr); Object.assign(sh.uniforms, this.U);
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float aTip; attribute vec4 aO; varying float vTip; uniform sampler2D uMask; uniform vec4 uPatch, uBox; uniform float uTime;')
        .replace('#include <begin_vertex>', `
  vec2 c0 = uPatch.xy, wp = c0 + mod(aO.xy - c0 + uPatch.z * 0.5, uPatch.z) - uPatch.z * 0.5; vec2 mu = (wp - uBox.xy) / uBox.zw; vec4 mk = textureLod(uMask, vec2(mu.x, 1.0 - mu.y), 0.0);
  float ds = length(wp - c0), sc = aO.w * (1.0 - smoothstep(uPatch.z * 0.30, uPatch.z * 0.49, ds)) * step(0.95, mk.r); float ca = cos(aO.z), sa = sin(aO.z);
  vec3 q = position; q.xz = mat2(ca, sa, -sa, ca) * q.xz; q *= vec3(1.0, 1.0, 1.0) * sc; q.xz += aTip * sc * 0.012 * vec2(sin(uTime * 1.7 + wp.x * 0.9 + wp.y * 0.6), cos(uTime * 1.3 + wp.y * 0.8));
  vec3 transformed = vec3(wp.x, mk.g, wp.y) + q; vTip = aTip;`);
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vTip;');
    };
    this.mesh = new THREE.Mesh(g, m); this.mesh.frustumCulled = false; this.mesh.receiveShadow = true; this.mesh.castShadow = false; this.mesh.visible = false; this.look.v.scene.add(this.mesh);
  }
  /** 从正上方照一张底图（包到齐一批重照一次） */
  shoot() {
    this.dirty = false;
    this.rt ||= new THREE.WebGLRenderTarget(1024, 1024, { type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false });
    this.top(this.rt, () => true); this.U.uMask.value = this.rt.texture;
  }
  /** 把草坪一块一块分开（路、花坛把它们隔开），每块给一个割草方向和一点深浅，存成一张小图 */
  lawns() {
    const n = 512, r = this.look.v.renderer, rt = new THREE.WebGLRenderTarget(n, n, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false }), px = new Uint8Array(n * n * 4);
    this.top(rt, (m) => !/野/.test(m.name)); r.readRenderTargetPixels(rt, 0, 0, n, n, px); rt.dispose();
    const id = new Int32Array(n * n), q = new Int32Array(n * n), out = new Uint8Array(n * n * 4), at = (i) => ((n - 1 - ((i / n) | 0)) * n + (i % n)) * 4; let c = 0; // 读回来的图上下是反的
    for (let s = 0; s < n * n; s++) {
      if (id[s] || px[at(s)] < 200) continue;
      let a = 0, b = 0, x = 0, z = 0, xx = 0, zz = 0, xz = 0; id[s] = ++c; q[b++] = s;
      while (a < b) {
        const i = q[a++], u = i % n, w = (i / n) | 0; x += u; z += w; xx += u * u; zz += w * w; xz += u * w;
        if (u > 0 && !id[i - 1] && px[at(i - 1)] >= 200) { id[i - 1] = c; q[b++] = i - 1; } if (u < n - 1 && !id[i + 1] && px[at(i + 1)] >= 200) { id[i + 1] = c; q[b++] = i + 1; }
        if (w > 0 && !id[i - n] && px[at(i - n)] >= 200) { id[i - n] = c; q[b++] = i - n; } if (w < n - 1 && !id[i + n] && px[at(i + n)] >= 200) { id[i + n] = c; q[b++] = i + n; }
      }
      x /= b; z /= b; const cx = xx / b - x * x, cz = zz / b - z * z, cc = xz / b - x * z, d = Math.hypot(cx - cz, 2 * cc) / (cx + cz + 1e-6), m2 = (b * B[2] * B[3]) / (n * n);
      const th = (d > 0.35 ? 0.5 * Math.atan2(2 * cc, cx - cz) : [0, 1.571, 0.785, 2.356][c % 4]) + 1.571; // 长的草坪顺着长边割；方的轮着换方向
      const zoo = x / n * B[2] + B[0] < -44 && z / n * B[3] + B[1] < -44, v = [Math.cos(th) * 127 + 128, Math.sin(th) * 127 + 128, ((c * 0.618) % 1) * 255, m2 < 40 || zoo ? 0 : 255];
      for (let i = 0; i < b; i++) out.set(v, q[i] * 4);
    }
    const g = out.slice(); for (let i = n + 1; i < n * n - n - 1; i++) if (!id[i]) { const k = [i - 1, i + 1, i - n, i + n].find((j) => id[j]); if (k !== undefined) g.copyWithin(i * 4, k * 4, k * 4 + 4); } // 边上往外多铺一格
    const t = new THREE.DataTexture(g, n, n, THREE.RGBAFormat); t.needsUpdate = true; this.look.U.uLawn.value.dispose(); this.look.U.uLawn.value = t; this.count = c;
  }
  top(rt, pick) {
    const v = this.look.v, r = v.renderer;
    const yes = (this.a ||= this.flat(1)), no = (this.b ||= this.flat(0)); const back = [], hide = [];
    const cam = new THREE.OrthographicCamera(-B[2] / 2, B[2] / 2, B[3] / 2, -B[3] / 2, 1, 60); cam.up.set(0, 0, -1); cam.position.set(B[0] + B[2] / 2, 30, B[1] + B[3] / 2); cam.lookAt(cam.position.x, 0, cam.position.z); cam.updateMatrixWorld();
    for (const [id, g] of Object.entries(v.pk?.groups || {})) if (/^(first|facade|out_)/.test(id)) g.traverse((o) => {
      if (!o.isMesh || !o.visible) return; const k = [].concat(o.material)[0].userData.look;
      if (k === 'leaf' || k === 'leaf0' || k === 'glass' || /树冠|白桦叶|果树叶/.test([].concat(o.material)[0].name)) { hide.push(o); o.visible = false; return; } // 树冠底下照样长草
      back.push([o, o.material]); o.material = k === 'grass' && pick([].concat(back[back.length - 1][1])[0]) ? yes : no;
    });
    const kids = v.scene.children.map((o) => [o, o.visible]); v.scene.children.forEach((o) => { if (o !== v.root) o.visible = false; });
    const groups = Object.entries(v.pk?.groups || {}).map(([id, g]) => [g, g.visible]); Object.entries(v.pk?.groups || {}).forEach(([id, g]) => { if (!/^(first|facade|out_)/.test(id)) g.visible = false; else if (v.game?.藏着?.has(id)) g.visible = true; }); // 照可见表藏着的院子包，拍底图时放出来
    const rt0 = r.getRenderTarget(), sh = r.shadowMap.autoUpdate, need = r.shadowMap.needsUpdate, cc = r.getClearColor(new THREE.Color()), ca = r.getClearAlpha(); r.shadowMap.autoUpdate = false; r.shadowMap.needsUpdate = false;
    r.setRenderTarget(rt); r.setClearColor(0, 0); r.clear(); r.render(v.scene, cam); r.setRenderTarget(rt0); r.setClearColor(cc, ca); r.shadowMap.autoUpdate = sh; r.shadowMap.needsUpdate = need;
    back.forEach(([o, m]) => { o.material = m; }); hide.forEach((o) => { o.visible = true; }); kids.forEach(([o, s]) => { o.visible = s; }); groups.forEach(([g, s]) => { g.visible = s; });
  }
  update(cam) {
    const v = this.look.v, on = this.look.on && (v.tier === 'medium' || v.tier === 'high' || v.game?.o.blades > 0) && cam.y < 7 && this.look.U.uOutside.value > 0.5 && v.mode !== 'coaster';
    if (!on) { if (this.mesh) this.mesh.visible = false; return; }
    if (!this.mesh) this.build();
    if (this.dirty) this.shoot();
    this.mesh.visible = true; this.mesh.geometry.instanceCount = 21000 * (v.game ? v.game.o.blades : 1);
    v.camera.getWorldDirection(this.d ||= new THREE.Vector3()); const l = Math.hypot(this.d.x, this.d.z) || 1; // 往看的方向挪一点，草叶多用在眼前
    this.U.uPatch.value.set(cam.x + (this.d.x / l) * S * 0.38, cam.z + (this.d.z / l) * S * 0.38, S, 0);
  }
  dispose() { this.rt?.dispose(); this.mesh?.geometry.dispose(); this.mesh?.material.dispose(); this.a?.dispose(); this.b?.dispose(); }
}

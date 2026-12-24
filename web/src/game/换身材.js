// 把一段动作换到某个人身上。骨头照转，只改胯（hips）的位置；走、跑、坐、抱东西这些，还会换上照他自己身材算出来的腿和手臂：脚才踩得实，手才不插进肚子。
// 八个人各有一行身材（info.rigs），换人只换名字。
// 用法：mixer.clipAction(fitClip(clip, info, '爸爸'))      info 就是 动作.json，名字用中文名或英文 id 都行
// 走和跑：timeScale = 真速度 ÷ speedOf(info, 'walk', '爸爸')
// pace、bounce 是性子：爷爷稳一点（慢、起伏小），妹妹蹦一点。pace 只用在站着、招手这类动作上，走跑看真速度。
const who = (info, n) => info.people[n] || Object.values(info.people).find((p) => p.id === n) || info.people['小设计师'];
export function speedOf(info, motion, name) { const r = info.rigs[who(info, name).rig]; return r.speed?.[motion] ?? (info.motions[motion]?.speed || 0) * r.legK; }
/** 躺下时背后的筒要让到身子右边。返回 [转 9 个数, 挪 3 个数]（站姿、米，一行一行排）；不用让就返回 null */
export function tubeOf(info, motion, name) { const t = info.rigs[who(info, name).rig].tube?.[motion]; return t ? [t.slice(0, 9), t.slice(9)] : null; }
export function fitClip(clip, info, name) {
  const p = who(info, name), rig = info.rigs[p.rig], base = info.rigs['小设计师'].hips, own = rig.own[clip.name], legs = rig.legs?.[clip.name], b = p.bounce ?? 1, line = (n) => Float32Array.from({ length: n }, (_, i) => i / info.fps);
  if (rig.legK === 1 && b === 1) return clip;
  const c = clip.clone();
  for (const t of c.tracks) {
    const leg = legs && /quaternion$/.test(t.name) && legs[t.name.slice(0, t.name.lastIndexOf('.'))]; if (leg) { t.times = line(leg.length / 4); t.values = Float32Array.from(leg); continue; }
    if (!/hips\.position$/.test(t.name)) continue;
    if (own) { t.times = line(own.length / 3); t.values = Float32Array.from(own); }
    else { t.times = t.times.slice(); t.values = t.values.map((v, i) => rig.hips[i % 3] + (v - base[i % 3]) * rig.legK); }
    if (b !== 1 && /^(idle|carry_idle)$/.test(clip.name)) { // 起伏大小：绕着平均高度缩放
      let m = 0; const n = t.values.length / 3; for (let i = 0; i < n; i++) m += t.values[i * 3 + 1] / n;
      if (b < 1) for (let i = 0; i < n; i++) t.values[i * 3 + 1] = m + (t.values[i * 3 + 1] - m) * b;
      else { let lo = Infinity; for (let i = 0; i < n; i++) lo = Math.min(lo, t.values[i * 3 + 1]); for (let i = 0; i < n; i++) t.values[i * 3 + 1] = lo + (t.values[i * 3 + 1] - lo) * b; }
    }
  }
  return c;
}

/** 贴脚：坡上、台阶上，两只脚各踩各的高低，胯跟着低一点，不悬空也不陷进去。动作文件都是在平地上做的，所以要在 mixer.update 之后再补这一步。
 *  const f = feet(THREE, model)          model 刚装好、还是站姿的时候叫一次
 *  每帧：f.undo(); mixer.update(dt); f.step(dt, on, y0, h)      on 站在地上没有？ y0 人站的高度，h(x, z) 查那一点地面多高（查不到给 null） */
export function feet(THREE, o) {
  const V = () => new THREE.Vector3(), G = (n) => o.getObjectByName(n), hips = G('hips'), wp = (b, v) => v.setFromMatrixPosition(b.matrixWorld), root = V(), q = new THREE.Quaternion(), q2 = new THREE.Quaternion(), dq = new THREE.Quaternion(), P = V(), K = V(), T = V(), n = V(), pole = V(), K2 = V(), a = V(), b = V(), fw = V(), side = V(), clamp = (x, l, h) => Math.max(l, Math.min(h, x));
  if (!hips || !G('foot_L')) return { undo() {}, step() {} }; o.updateMatrixWorld(true); wp(o, root);
  const L = ['L', 'R'].map((S) => { const t = G('thigh_' + S), s = G('shin_' + S), f = G('foot_' + S), e = G('toe_' + S), A = wp(f, V()), k = wp(s, V()); return { t, s, f, lt: wp(t, V()).distanceTo(k), ls: k.distanceTo(A), a0: A.y - root.y, toe: wp(e, V()).distanceTo(A) * 1.95, g: 0, tilt: 0, A: V(), last: V(), P: V(), p: 1, seen: false }; });
  let k = 0, d = 0, kept = null; const all = [hips, ...L.flatMap((l) => [l.t, l.s, l.f])];
  const spin = (bone, D) => { bone.getWorldQuaternion(q).premultiply(D); bone.parent.getWorldQuaternion(q2).invert(); bone.quaternion.copy(q2.multiply(q)); bone.updateMatrixWorld(true); };
  return {
    L, undo() { if (!kept) return; hips.position.y = kept[0]; for (let i = 1; i < all.length; i++) all[i].quaternion.copy(kept[i]); kept = null; },
    step(dt, on, y0, h) {
      k += ((on ? 1 : 0) - k) * (1 - Math.exp(-18 * dt)); if (!on && k < 0.004) { k = d = 0; for (const l of L) l.g = l.tilt = 0, l.seen = false; return; }
      o.updateMatrixWorld(true); const sc = o.matrixWorld.getMaxScaleOnAxis(); fw.set(0, 0, 1).transformDirection(o.matrixWorld); fw.y = 0; fw.normalize(); side.set(fw.z, 0, -fw.x); let lo = 9;
      for (const l of L) {
        wp(l.f, l.A); wp(l.t, l.P); const up = Math.max(0, l.A.y - y0 - l.a0 * sc), fly = clamp((up - 0.012) / 0.05, 0, 1); l.p = 1 - fly; l.up = up; // p：脚踩着地没有
        const at = (z) => clamp((h(l.A.x + fw.x * z, l.A.z + fw.z * z) ?? y0) - y0, -0.42, 0.42), H = at(-0.045 * sc), M = at(l.toe * sc), hi = Math.max(H, M), flat = Math.abs(M - H) < 0.085 * sc; let g = flat ? H + (M - H) * 0.045 / (0.045 + l.toe) : hi, r = 34;
        if (fly > 0.2 && l.seen && dt > 0) { const v = clamp(((l.A.x - l.last.x) * fw.x + (l.A.z - l.last.z) * fw.z) / dt, 0, 5); g = Math.min(0.26, Math.max(g, at(l.toe * sc + v * 0.035))); r = 26; } // 抬着的脚先看前面一点：要上台阶就早点抬
        l.last.copy(l.A); l.g = l.seen ? l.g + (g - l.g) * (1 - Math.exp(-r * dt)) : g; l.seen = true; const tl = flat ? Math.atan2(M - H, (0.045 + l.toe) * sc) : 0; l.tilt += (tl * (0.35 + 0.65 * l.p) - l.tilt) * (1 - Math.exp(-22 * dt)); lo = Math.min(lo, l.g * (0.25 + 0.75 * l.p));
      }
      for (const l of L) l.A.y -= 0.75 * Math.max(0, Math.min(l.up, l.g)) * k; // 台阶已经把脚抬高了，动作里自己抬的那份就少抬一点
      d += (clamp(lo, -0.3, 0.06) - d) * (1 - Math.exp(-20 * dt)); let D = d * k;
      for (const l of L) { const R = (l.lt + l.ls) * 0.998, x = l.A.x - l.P.x, z = l.A.z - l.P.z, m = Math.sqrt(Math.max(0, R * R - x * x - z * z)); D = Math.min(D, l.A.y + l.g * k + m - l.P.y); } // 腿不够长，胯就再低一点
      kept = all.map((x, i) => (i ? x.quaternion.clone() : x.position.y)); hips.position.y += D / sc; hips.updateMatrixWorld(true);
      for (const l of L) {
        wp(l.t, P); wp(l.s, K); T.copy(l.A); T.y += l.g * k; wp(l.f, a); if (a.distanceToSquared(T) < 1e-9 && Math.abs(l.tilt) < 1e-3) continue; l.f.getWorldQuaternion(q); const keep = q.clone();
        n.copy(T).sub(P); const c = clamp(n.length(), Math.abs(l.lt - l.ls) + 0.002, (l.lt + l.ls) * 0.9995); n.normalize(); pole.copy(K).sub(P); pole.addScaledVector(n, -pole.dot(n)); if (pole.lengthSq() < 1e-8) pole.copy(fw); pole.normalize();
        const x = (c * c + l.lt * l.lt - l.ls * l.ls) / (2 * c), y = Math.sqrt(Math.max(0, l.lt * l.lt - x * x)); K2.copy(P).addScaledVector(n, x).addScaledVector(pole, y);
        spin(l.t, dq.setFromUnitVectors(a.copy(K).sub(P).normalize(), b.copy(K2).sub(P).normalize())); wp(l.s, K); wp(l.f, a); spin(l.s, dq.setFromUnitVectors(a.sub(K).normalize(), b.copy(P).addScaledVector(n, c).sub(K).normalize()));
        q.copy(keep).premultiply(dq.setFromAxisAngle(side, -l.tilt * k)); l.f.parent.getWorldQuaternion(q2).invert(); l.f.quaternion.copy(q2.multiply(q)); l.f.updateMatrixWorld(true);
      }
    },
  };
}

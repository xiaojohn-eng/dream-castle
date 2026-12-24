// 坐标换算：项目坐标（米，Z 朝上，+Y=北=进门方向，+X=东=右手边）→ three.js（Y 朝上）：x 不变，y = 项目 z，z = -项目 y。
// glTF 由 Blender 导出时已做同样的换算，所以模型直接放；总图里的点要经过这里。
import * as THREE from 'three';

export const P = (x, y, z = 0) => new THREE.Vector3(x, z, -y);
export const setP = (v, x, y, z = 0) => v.set(x, z, -y);

// 项目坐标的 2D 多边形 → three 的 Shape（Shape 在 XY 平面，放平时绕 X 轴转 -90°，shape.y 对应项目 y）
export function shapeOf(poly, holes = []) {
  const s = new THREE.Shape(poly.map(([x, y]) => new THREE.Vector2(x, y)));
  for (const h of holes) s.holes.push(new THREE.Path(h.map(([x, y]) => new THREE.Vector2(x, y))));
  return s;
}

export function centroid(poly) {
  let a = 0, cx = 0, cy = 0;
  for (let i = 0; i < poly.length; i++) {
    const [x0, y0] = poly[i], [x1, y1] = poly[(i + 1) % poly.length];
    const f = x0 * y1 - x1 * y0; a += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f;
  }
  if (Math.abs(a) < 1e-9) return [poly.reduce((s, p) => s + p[0], 0) / poly.length, poly.reduce((s, p) => s + p[1], 0) / poly.length];
  return [cx / (3 * a), cy / (3 * a)];
}

export function bbox(poly) {
  const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

export function inPoly(x, y, poly) {
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
}

// 可重复的随机数（同一份总图每次生成一样）
export function rng(seed = 1) {
  let a = seed >>> 0;
  return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

export function randomIn(poly, rand) {
  const [x0, y0, x1, y1] = bbox(poly);
  for (let k = 0; k < 40; k++) { const x = x0 + rand() * (x1 - x0), y = y0 + rand() * (y1 - y0); if (inPoly(x, y, poly)) return [x, y]; }
  return centroid(poly);
}

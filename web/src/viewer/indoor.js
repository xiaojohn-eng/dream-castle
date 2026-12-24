// 屋里的亮法：三维看房（look.js）和游戏共用。只有几个数和几小段，不带图、不引别的文件，单独拿走就能用。
// 坐标都是 three 的（y 朝上，z = −平面图的 y）。

// 只有一层光影图的房间：光影图的数 × ONE（校白、提亮）+ FILL（匀匀的一点底光）
export const ONE = { day: [1.80, 2.24, 3.05], dusk: [1.20, 1.34, 1.80], night: [0.42, 0.435, 0.52] };
export const FILL = { day: [0.235, 0.25, 0.28], dusk: [0.085, 0.08, 0.098], night: [0.032, 0.033, 0.042] };
export const DARK = { day: 1.10, dusk: 0.50, night: 0.18 }; // 光影图全黑的面，至少这么亮
export const ROOM = { day: [0.55, 0.54, 0.52], dusk: [0.22, 0.19, 0.16], night: [0.06, 0.05, 0.042] }; // 站在屋里时玻璃上照出来的颜色
const INK = { day: 3.1, dusk: 1, night: 1 }; // 人在屋里时窗外亮几倍：白天的窗外总比屋里亮；傍晚、夜里不动

/** 窗外亮几倍。outside：1 = 人在室外（一定是 1 倍，一点不变），0 = 人在屋里，中间是进出门 */
export const ink = (time, outside) => 1 + (INK[time] - 1) * (1 - outside) ** 1.5;

/** 这个点算不算在屋里：一二楼整栋；屋顶上只有玻璃亭、更衣间、钟房算，露台算室外 */
export function inHouse(p) {
  const x = Math.abs(p.x);
  if (p.y < 10.6) return x < 27 && p.z < 3 && p.z > -30;
  return p.y < 16 && ((x < 6.9 && p.z < -5.1 && p.z > -18.9) || (x < 4 && p.z < 0.9 && p.z > -4.7) || (p.x > 8.3 && p.x < 13.7 && p.z < -5.3 && p.z > -10.7));
}

/** 着色器里用：光影图有些墙和吊顶烘出来是全黑的，补成一面匀亮的墙；补的是近白的光，不发橙。
 *  irr 现在的光，raw 光影图原来有多亮，was 旧画质这里有多亮（没有就给 0），dark 就是 DARK */
export const LIFT = /* glsl */`vec3 lookLift(vec3 irr, float raw, float was, float dark) {
  float lo = mix(max(was * 1.05, dark), was * 0.88, smoothstep(0.02, 0.18, raw)); return irr + vec3(1.01, 1.0, 0.97) * max(lo - dot(irr, vec3(0.3, 0.6, 0.1)), 0.0);
}`;

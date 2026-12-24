// 玻璃.js —— 屋里的清玻璃。游戏（世界.js）和看房（look.js）共用，不引别的文件。
// 毛病在哪：屋里的玻璃没有光影图，游戏里又不算灯，于是成了一张 28% 的纯白片；电梯前后七八个面一叠，人就泡在雾里。
// 做法：不用镜透，还是普通半透明，一遍画完，画的次数一次不多。每个面正看约 3%（一片玻璃有两个面，约 5%），越斜越亮；亮的颜色取屋里、天上现在的亮，夜里跟着暗，不会自己发光。
// 杯子、水晶坠和窗用的是同一种料，靠形状认：弯得厉害的、斜着的小面多留一点白，免得杯子和水晶不见了。
// 退回老写法：把 世界.js、look.js 里叫 穿玻璃 / 玻璃着色 的那行去掉（或把下面的 开 改成 false）。
const 开 = true;
const 屋默认 = { value: { x: 0.55, y: 0.54, z: 0.52 } }, 天默认 = { value: { x: 0.42, y: 0.56, z: 0.80 } }, 外默认 = { value: 0 };
let 光 = {}; // look.js 的那份数：uRoomC 屋里多亮、uHazeA 天边什么颜色、uOutside 人在不在室外。换时段它自己会变
export const 接光 = (U) => { 光 = U; };

// 底：一个面正看挡多少；边：最斜时挡多少；弯：弯的、斜的小件多挡多少；色：玻璃本身的颜色
const 路 = {
  清: { 底: 0.012, 边: 0.46, 弯: 0.24, 色: [0.86, 0.94, 0.92] },
  片: { 底: 0.012, 边: 0.46, 弯: 0, 色: [0.86, 0.94, 0.92] }, // 只做大片的料（电梯、栏杆、玻璃顶）：斜顶不能当成水晶，不然夜里抬头是一道道白光
  踏: { 底: 0.060, 边: 0.50, 弯: 0, 色: [0.78, 0.95, 0.89] }, // 楼梯踏板、连桥：比栏板厚一点，低头看得出脚下有板
  绿: { 底: 0.420, 边: 0.70, 弯: 0, 色: [0.24, 0.66, 0.47] }, // 踏板的绿边
};
/** 这种料走哪条路；不归这里管的（磨砂、彩色、镜子、灯罩、水、鱼鳍；花柱外面那圈减反射玻璃本来就只有 4%，也不动）回空，照旧 */
export function 哪路(name = '') {
  if (!开 || /磨砂|背漆|彩色|灯|镜|防撞|水|减反射/.test(name)) return null;
  return /绿边/.test(name) ? '绿' : /防滑|踏步/.test(name) ? '踏' : /超白|护栏玻璃/.test(name) ? '片' : /^玻璃_清/.test(name) ? '清' : null;
}
const f3 = (a) => a.map((x) => x.toFixed(3)).join(', ');
/** 往着色器里加一段。用在任何一种 three 自带的料上都行 */
export function 玻璃着色(s, name, 屋 = 光.uRoomC || 屋默认) {
  const k = 路[哪路(name)]; if (!k) return;
  s.uniforms.uBlRoom = 屋; s.uniforms.uBlSky = 光.uHazeA || 天默认; s.uniforms.uBlOut = 光.uOutside || 外默认;
  s.vertexShader = 'varying vec3 vBlN, vBlV;\n' + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n vBlN = normalMatrix * normal; vBlV = -mvPosition.xyz;');
  s.fragmentShader = 'varying vec3 vBlN, vBlV; uniform vec3 uBlRoom, uBlSky; uniform float uBlOut;\n' + s.fragmentShader.replace('#include <opaque_fragment>', /* glsl */`{
    vec3 bn = normalize(vBlN), bv = normalize(vBlV); if (dot(bn, bv) < 0.0) bn = -bn;
    mat3 bm = transpose(mat3(viewMatrix)); vec3 bw = bm * bn, br = bm * reflect(-bv, bn);
    float bend = smoothstep(4.0, 30.0, length(fwidth(bn)) / max(length(fwidth(vBlV)), 1e-5)); // 每米转多少：平板是 0，杯子几十
    float tilt = smoothstep(0.12, 0.30, abs(bw.y)) * (1.0 - smoothstep(0.93, 0.985, abs(bw.y))); // 水晶坠的小斜面；窗和栏板是正的，不算
    tilt *= 1.0 - step(9.6, cameraPosition.y - (bm * vBlV).y); // 屋顶那层斜着的是玻璃顶，不是水晶
    float small = max(bend, tilt), base = ${k.底.toFixed(3)} + ${k.弯.toFixed(3)} * small;
    float ed = 0.016 + ${(k.边 - 0.016).toFixed(3)} * pow(1.0 - clamp(dot(bn, bv), 0.0, 1.0), 4.0);
    float streak = smoothstep(0.86, 1.0, sin(dot(br, vec3(4.1, 2.3, 3.3)))); ed += streak * (0.022 + 0.20 * ${k.弯 > 0 ? '1.0' : '0.0'} * small); // 走动时玻璃上滑过去的一道亮
    vec3 lit = mix(uBlRoom * 1.6, uBlSky * 1.1, uBlOut * step(0.001, uBlSky.g)); // 省电档没有天空的数（是 0），就只用屋里的
    float ba = 1.0 - (1.0 - base) * (1.0 - ed);
    outgoingLight = (vec3(${f3(k.色)}) * lit * base * (1.0 - ed) + lit * (0.75 + 0.75 * smoothstep(-0.2, 0.9, br.y)) * ed) / ba; diffuseColor.a = ba;
  }
#include <opaque_fragment>`);
}
/** 游戏用：给一张刚做好的皮穿上。游戏的屋里不分白天夜里，一直是白天那份光，玻璃也照那份亮，不然夜里亮屋子里夹着一条条灰 */
export function 穿玻璃(m) {
  const k = 哪路(m.name); if (!k || !m.transparent) return m;
  const old = m.onBeforeCompile, key = m.customProgramCacheKey; m.toneMapped = true; m.forceSinglePass = true;
  m.onBeforeCompile = function (s, r) { old?.call(this, s, r); 玻璃着色(s, m.name, 屋默认); }; m.onBeforeCompile.had = old?.had; m.customProgramCacheKey = function () { return `${key ? key.call(this) : ''}玻璃${k}`; }; return m;
}

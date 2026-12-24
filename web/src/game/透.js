// 三样小着色：③跟着小人走的柔光（只照人，不照墙，脸在暗屋里也亮）；①挡在镜头和小人中间的墙、柱子、家具，在小人四周变半透（按点子漏掉一些像素，不用排序）；②小人身上一圈被天光照亮的边。
import { Vector4, Vector3, Color } from 'three';
export const WHO = { value: new Vector4(0, 0, -5, 0) }, FOOT = { value: 0 }; // 小人胸口在镜头里的位置，w = 开多少；脚底高度
export const GAP = { value: 0.33 }; // 离小人的身子（一根竖着的轴）多近的东西不变透（米）。人半宽 0.36：紧贴着的门板也算挡着
export const RIM = { value: new Color(0.40, 0.50, 0.64) };
export const KEY = { value: new Vector3(0.25, 0.25, 0.25) }; // 柔光多亮：屋外一点点，屋里多
const DID = new WeakMap(); // 每张皮加过哪几种着色：同一种只加一次，加两遍着色器会报错，东西就看不见了。记号也挂在着色函数上：别处复制皮时把函数抄走，记号就跟着走
const marks = (m) => new Set([...(DID.get(m) || []), ...(Object.hasOwn(m, 'onBeforeCompile') ? m.onBeforeCompile.had || [] : [])]);
/** 复制一张皮：着色和「加过了」的记号一起抄。要复制加过着色的皮，都用这个，别自己 clone 再抄函数 */
export function dup(m) { const x = m.clone(); if (Object.hasOwn(m, 'onBeforeCompile')) x.onBeforeCompile = m.onBeforeCompile; if (Object.hasOwn(m, 'customProgramCacheKey')) x.customProgramCacheKey = m.customProgramCacheKey; DID.set(x, marks(m)); return x; }
export const chain = (m, k, f) => { const had = marks(m); if (had.has(k)) return; had.add(k); DID.set(m, had); const old = m.onBeforeCompile, key = m.customProgramCacheKey?.bind(m); m.onBeforeCompile = (s, r) => { old?.call(m, s, r); f(s); }; m.onBeforeCompile.had = had; m.customProgramCacheKey = () => (key ? key() : '') + k; };
export function seeThrough(m) {
  if (m.userData.透 || m.transparent) return m; m.userData.透 = true;
  chain(m, '透' + (m.vertexColors ? 'c' : ''), (s) => {
    s.uniforms.uWho = WHO; s.uniforms.uFoot = FOOT; s.uniforms.uGap = GAP; s.vertexShader = 'varying vec4 vWho;\n' + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n vWho = vec4(mvPosition.xyz, (modelMatrix * vec4(transformed, 1.0)).y);');
    s.fragmentShader = 'varying vec4 vWho; uniform vec4 uWho; uniform float uFoot, uGap;\n' + s.fragmentShader.replace('void main() {', `void main() {
 if (uWho.w > 0.01 && vWho.w > uFoot + 0.22) { float L = length(uWho.xyz), f = length(vWho.xyz), nr = uWho.w * (1.0 - smoothstep(L * 0.48, L * 0.56, f)); vec3 v = vWho.xyz / f, U = (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz; float b = dot(v, U), cv = dot(uWho.xyz, v), h = clamp((b * cv - dot(uWho.xyz, U)) / max(1.0 - b * b, 0.05), -0.45, 0.45); vec3 P = uWho.xyz + U * h; float s = max(dot(P, v), 0.01); if (f < s - uGap) { float k = f / s, R = 0.26 + 0.72 * k, r = length(P - v * s) * k; float a = 1.0 - uWho.w * (1.0 - smoothstep(R * 0.84, R * 1.08, r)); a = min(a, 1.0 - nr); if (a < 0.995 && fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(0.06711056, 0.00583715)))) > a) discard; } }`);
  }); return m;
}
export function rim(m, k = 1) { chain(m, '边' + k, (s) => { s.uniforms.uRim = RIM; s.uniforms.uKey = KEY; s.fragmentShader = 'uniform vec3 uRim, uKey;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `{ vec3 rn = normalize(normal), rv = normalize(vViewPosition); float up = 0.5 + 0.5 * dot(rn, normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz)); vec3 kd = normalize(vec3(-0.25, 0.0, 1.0) + 0.55 * (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz); float kw = 0.5 + 0.5 * dot(rn, kd); outgoingLight += diffuseColor.rgb * uKey * kw * kw; outgoingLight += uRim * pow(1.0 - clamp(dot(rn, rv), 0.0, 1.0), 2.6) * (0.25 + 0.9 * up) * ${k.toFixed(2)}; }\n#include <opaque_fragment>`); }); return m; }

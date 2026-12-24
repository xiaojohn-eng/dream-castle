// 网速估计和大小显示：按钮上写「约 X MB · 约 Y 秒」，慢网时提示先看全景。
// 速度先按浏览器给的 downlink 估（没有就按 1 MB/s），每下完一个文件用实测值滑动修正。
let mbps = (() => { const d = navigator.connection?.downlink; return d ? Math.max(0.1, d / 8) : 1; })(); // MB/s
let samples = 0;

/** 记一次下载：字节数、毫秒 */
export function noteSpeed(bytes, ms) {
  if (!bytes || bytes < 30e3 || !ms) return;
  const v = bytes / 1e6 / (ms / 1000);
  mbps = samples ? mbps * 0.6 + v * 0.4 : v;
  samples++;
}
export const speed = () => mbps;
export const mb = (bytes) => (bytes >= 1e6 ? (bytes / 1e6).toFixed(1) : (bytes / 1e6).toFixed(2)).replace(/\.?0+$/, '') || '0';
export const secs = (bytes) => Math.max(1, Math.round(bytes / 1e6 / mbps));
/** 「约 1.2 MB · 约 4 秒」 */
export const sizeLabel = (bytes) => (bytes ? `约 ${mb(bytes)} MB · 约 ${secs(bytes)} 秒` : '');

/** 带进度地取一个文件（fetch 流），给全景、效果图预取用 */
export async function fetchWithProgress(url, onProgress, signal) {
  const t0 = performance.now();
  const r = await fetch(url, { signal });
  if (!r.ok) throw new Error(`${url} 读不到（${r.status}）`);
  const total = +r.headers.get('content-length') || 0;
  if (!r.body || !onProgress) { const b = await r.blob(); noteSpeed(b.size, performance.now() - t0); return b; }
  const reader = r.body.getReader(); const parts = []; let got = 0;
  for (;;) { const { done, value } = await reader.read(); if (done) break; parts.push(value); got += value.length; onProgress(got, total); }
  noteSpeed(got, performance.now() - t0);
  return new Blob(parts, { type: r.headers.get('content-type') || '' });
}

/** 浏览器能不能开三维（WebGL2 或 WebGL1） */
export function webglOK() {
  try {
    if (new URLSearchParams(location.search).has('noweb3d')) return false;
    const c = document.createElement('canvas');
    const gl = c.getContext('webgl2') || c.getContext('webgl');
    const ok = !!gl;
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
    return ok;
  } catch { return false; }
}

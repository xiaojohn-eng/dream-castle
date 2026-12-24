// 开门页、真开场共用的九张小图（八个小人、一张城堡）。认得 AVIF 就用新的，合起来 139 KB；认不得就用旧的，194 KB。
// 两边都来这里问，答案同一个，同一个人不会新旧各下一份。这里不上网：拿一张 8×8 的小图试解。
const 旧 = import.meta.glob('./数据/开场/*-s.webp', { query: '?url', import: 'default', eager: true }), 新 = import.meta.glob('./数据/开场/*-s.avif', { query: '?url', import: 'default', eager: true });
const 老 = (n) => 旧[`./数据/开场/${n}-s.webp`], 坏了 = new Set(); let 好 = false;
const 试 = (async () => {
  const b = new Blob([Uint8Array.from(atob('AAAAHGZ0eXBhdmlmAAAAAG1pZjFhdmlmbWlhZgAAANZtZXRhAAAAAAAAACFoZGxyAAAAAAAAAABwaWN0AAAAAAAAAAAAAAAAAAAAACJpbG9jAAAAAERAAAEAAQAAAAAA+gABAAAAAAAAACUAAAAjaWluZgAAAAAAAQAAABVpbmZlAgAAAAABAABhdjAxAAAAAA5waXRtAAAAAAABAAAAVmlwcnAAAAA4aXBjbwAAAAxhdjFDgSACAAAAABRpc3BlAAAAAAAAAAgAAAAIAAAAEHBpeGkAAAAAAwgICAAAABZpcG1hAAAAAAAAAAEAAQOBAgMAAAAtbWRhdBIACgg4CL9pAQ0GkDIXFsJjBKAA8oAAAABIWDG4yqi8K4RgXGQ='), (c) => c.charCodeAt(0))], { type: 'image/avif' }), u = URL.createObjectURL(b), c = document.createElement('canvas'), x = c.getContext('2d', { willReadFrequently: true }), 对 = (m) => { x.clearRect(0, 0, 8, 8); x.drawImage(m, 0, 0); const [R, G, B, A] = x.getImageData(4, 4, 1, 1).data; return A > 250 && Math.abs(R - 200) + Math.abs(G - 120) + Math.abs(B - 40) < 40; }; c.width = c.height = 8;
  try { const i = new Image(); await new Promise((ok, no) => { i.onload = ok; i.onerror = no; i.src = u; }); return 对(i) && (typeof createImageBitmap === 'undefined' || 对(await createImageBitmap(b, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }))); } finally { URL.revokeObjectURL(u); }
})().catch(() => false);
/** 问好了没有：最多等 0.3 秒，没答上来就用旧的 */
export const 认 = Promise.race([试, new Promise((r) => setTimeout(r, 300, false))]).then((v) => (好 = !!v));
export const 小图 = (n) => (好 && !坏了.has(n) && 新[`./数据/开场/${n}-s.avif`]) || 老(n);
/** 给一张 <img> 摆上谁的小图。问好了再给网址，免得先下了旧的；新的读坏了，换回旧的 */
export function 摆(im, n) { im.dataset.小 = n; return 认.then(() => { if (im.dataset.小 !== n) return; const u = 小图(n); if (im.getAttribute('src') !== u) im.src = u; if (u === 老(n)) return; im.addEventListener('error', () => { 坏了.add(n); if (im.getAttribute('src') === u) im.src = 老(n); }, { once: true }); }); }
/** 一段网页里写了 data-小 的，都摆上 */
export const 摆全 = (el) => Promise.all([...el.querySelectorAll('img[data-小]')].map((im) => 摆(im, im.dataset.小)));

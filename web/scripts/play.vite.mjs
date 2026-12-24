// 造游戏页 play.html，和首页放在同一层。先造整站，再跑这一份：它不清空成品夹，只往里加 play.html 和 assets/ 里的几个文件。
// 单独造一份，是为了看房页的包一个字不变、一个字不多下。
import { defineConfig } from 'vite';
import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(p, import.meta.url));
export default defineConfig({
  root: at('..'), base: './', publicDir: false,
  cacheDir: process.env.CASTLE_VITE_CACHE || undefined,
  plugins: [{ name: 'strip-sourcemap-comment', renderChunk(code) { return code.includes('sourceMappingURL=') ? { code: code.replace(/\/\/# sourceMappingURL=[^\s"'`\\]+/g, ''), map: null } : null; } }],
  build: {
    target: 'es2020', outDir: process.env.CASTLE_DIST || at('../dist'), emptyOutDir: false, copyPublicDir: false, assetsDir: 'assets', sourcemap: false, chunkSizeWarningLimit: 9000,
    rolldownOptions: { input: at('../play.html'), output: { hashCharacters: 'hex', codeSplitting: { groups: [{ name: 'play-pre', test: /preload-helper/, priority: 9 }, { name: 'play-three', test: /node_modules[\\/]three/ }, { name: 'play-viewer', test: /src[\\/]viewer[\\/]/ }] } } },
  },
});

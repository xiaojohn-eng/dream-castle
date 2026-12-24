// Vite 配置：base 用 './'，放在网站的哪个子路径下都能用。
import { defineConfig } from 'vite';
import { fileURLToPath } from 'node:url';

export default defineConfig({
  base: './',
  // 第三方库（Spark）的打包里自带 sourceMappingURL 注释，指向不存在的 .map；隐私检查不许有，打包时去掉
  plugins: [{ name: 'strip-sourcemap-comment', renderChunk(code) { return code.includes('sourceMappingURL=') ? { code: code.replace(/\/\/# sourceMappingURL=[^\s"'`\\]+/g, ''), map: null } : null; } },
  ],
  resolve: {
    // N8AO 的包里顺带引用了 postprocessing（我们只用它的 N8AOPass，不用 postprocessing），这里换成空壳，避免多打一个库。
    alias: { postprocessing: fileURLToPath(new URL('./src/stubs/postprocessing-stub.js', import.meta.url)) },
  },
  build: {
    target: 'es2020',
    outDir: process.env.CASTLE_DIST || 'dist', // 上线包构建到别处时用 CASTLE_DIST 给绝对路径，不碰 dist
    emptyOutDir: true,
    assetsDir: 'assets',
    chunkSizeWarningLimit: 1600,
    sourcemap: false,
    license: { fileName: '许可.md' }, // 程序库的版权行，署名页放链接
    // 文件名里的哈希只用 0-9 和 a-f，免得碰巧拼出单词
    rollupOptions: { output: { hashCharacters: 'hex' } },
  },
  server: { host: '127.0.0.1' },
});

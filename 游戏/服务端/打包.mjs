// 打成一个文件：node 打包.mjs → server.mjs（服务器上只要这一个文件和 Node 20 以上）
import { createRequire } from 'node:module'; import fs from 'node:fs'; import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(p, import.meta.url)); const { rolldown } = await import(createRequire(at('../../web/package.json')).resolve('rolldown'));
const WS = fs.readFileSync(createRequire(at('src/server.mjs')).resolve('ws').replace(/[^/\\]+$/, 'LICENSE'), 'utf8').trim(); // ws 打在里面，它的许可全文要一起带着
const b = await rolldown({ input: at('src/server.mjs'), platform: 'node', external: ['bufferutil', 'utf-8-validate'] }); 
await b.write({ file: at('server.mjs'), format: 'esm', minify: true, banner: '// 打包出来的，别手改。源文件 src/server.mjs，重打：node 打包.mjs。里面含 ws 8.23.4，它的许可全文：\n/*! ws\n' + WS + '\n*/', codeSplitting: false }); await b.close(); console.log('打好了', (fs.statSync(at('server.mjs')).size / 1024).toFixed(0), 'KB');

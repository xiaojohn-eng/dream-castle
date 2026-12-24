// 在自己电脑上开城堡：先在 web/ 里 npm ci、npm run build，再回到这里 node 跑起来.mjs
//   node 跑起来.mjs            只有这台电脑能开：http://localhost:4407/
//   node 跑起来.mjs --家里      同一个 Wi-Fi 里的手机、平板也能开（会列出该开哪个网址）
//   PORT=5000 node 跑起来.mjs   换个端口
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), DIST = path.join(HERE, 'web', 'dist'), E = process.env;
if (!fs.existsSync(path.join(DIST, 'play.html'))) { console.error('还没有做好的网页。先跑这两条：\n  npm --prefix web ci\n  npm --prefix web run build'); process.exit(1); }
E.STATIC ||= DIST; E.PORT ||= '4407';
const home = process.argv.includes('--家里') || process.argv.includes('--lan'), urls = [`http://localhost:${E.PORT}`];
if (home) { E.HOST ||= '0.0.0.0'; for (const L of Object.values(os.networkInterfaces())) for (const a of L || []) if (a.family === 'IPv4' && !a.internal) urls.push(`http://${a.address}:${E.PORT}`); }
await import(pathToFileURL(path.join(HERE, '游戏', '服务端', 'server.mjs')).href);
console.log('打开这个网址就能进城堡：'); for (const u of urls) console.log(`  看房子  ${u}/\n  进去玩  ${u}/play.html`);

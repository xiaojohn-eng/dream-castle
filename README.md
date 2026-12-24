# 梦想城堡

![从大门看城堡](图/1-城堡.jpg)

一个孩子讲了一段话，说想要一座什么样的房子：门口有大喷泉，屋里有玻璃旋转楼梯和透明电梯，楼顶是泳池，花园里养着羊驼和梅花鹿，喷泉旁边还有一座小小的过山车。这里就是照那段话做出来的城堡。在浏览器里就能走进去，还能几个人一起玩。

**设计：小设计师（一个孩子）**。原话在 [00-设计/孩子原话.md](00-设计/孩子原话.md)，一个字没改。做的时候，建模、画图、写代码用了 AI 帮忙。

[English below](#dream-castle)

| | |
|---|---|
| ![一起玩](图/2-一起玩.jpg) | ![选小人](图/3-选小人.jpg) |
| 几个人在同一座城堡里玩 | 八个小人，挑一个 |
| ![孩子的房间](图/4-孩子的房间.jpg) | ![雨林房](图/5-雨林房.jpg) |
| 孩子的房间，照圆明园的样子做 | 雨林房，脚下是玻璃，玻璃下面是花 |
| ![打闹区](图/6-打闹区.jpg) | ![总平面图](图/7-总平面图.jpg) |
| 一层的打闹区 | 整座庄园的平面图 |

## 在自己电脑上跑

要一台普通电脑，大约 2 GB 空地方。不用装 Blender，做好的模型都在仓库里。

1. 装 [Node.js](https://nodejs.org/zh-cn/download)，要 22.12 或更新的版本。装好以后开一个命令行窗口，敲 `node -v`，能看到版本号就对了。
2. 把仓库拉下来（没有 git 就在 GitHub 页面上点 Code → Download ZIP，解开）：

   ```
   git clone --depth 1 https://github.com/xiaojohn-eng/dream-castle.git
   cd dream-castle
   ```

3. 装网页要用的库（一两分钟）：

   ```
   npm --prefix web ci
   ```

4. 做成网页（一两分钟）：

   ```
   npm --prefix web run build
   ```

5. 开起来：

   ```
   node 跑起来.mjs
   ```

6. 用 Chrome、Edge、Safari 或 Firefox 打开：
   - 进城堡玩：<http://localhost:4407/play.html>
   - 看房子、全景、效果图、平面图：<http://localhost:4407/>

不玩了，回到命令行窗口按 Ctrl+C。4407 这个端口有人用了就换一个：Mac、Linux 敲 `PORT=5000 node 跑起来.mjs`；Windows 的 PowerShell 敲 `$env:PORT=5000; node 跑起来.mjs`。

怎么走：WASD 跑，空格跳，鼠标看四周，E 互动，F 抱和牵手，Q 表情，M 看图纸。手机上左边拖着走，右边拖着看。

## 两个人一起玩

**同一台电脑上试**：先在一个窗口里打开 `play.html`，选好小人进去。这时网址后面会多出 `#room=六位房间号`。把整条网址拷到**另一个浏览器，或者无痕窗口**里打开，再选一个小人，两个人就在同一座城堡里了。（同一个浏览器再开一个普通标签不行，它会当成是你自己回来了。）

**家里的手机、平板也来玩**：连同一个 Wi-Fi，改用这条开：

```
node 跑起来.mjs --家里
```

它会列出几个网址，手机打开 `http://192.168.…:4407/play.html` 那条，再把房间网址发给家里人。电脑的防火墙要是问，点「允许」。

一间房最多 8 个人。没有打字聊天，服务端不记名字，也不往硬盘上写东西；人都走了，房间过半小时就忘掉。

## 放到自己的服务器上

下面用 `example.com` 当例子，城堡放在 `https://example.com/castle/`。

1. 照上面第 3、4 步做好网页，把 `web/dist/` 里的东西传到服务器上网站的 `castle` 夹。
2. 把 `游戏/服务端/server.mjs` 这一个文件也传上去，用 Node 22 跑起来，让它一直开着（systemd、pm2 都行）：

   ```
   HOST=127.0.0.1 PORT=4407 TRUST_PROXY=1 ORIGINS=https://example.com node server.mjs
   ```

3. 在 nginx 里把 `/castle/ws` 转给它，别的照普通网页发：

   ```nginx
   location /castle/ws {
       proxy_pass http://127.0.0.1:4407;
       proxy_http_version 1.1;
       proxy_set_header Upgrade $http_upgrade;
       proxy_set_header Connection "upgrade";
       proxy_set_header Host $host;
       proxy_set_header X-Real-IP $remote_addr;
       proxy_read_timeout 120s;
   }
   location /castle/ {
       root /path/to/site;
       gzip on;
       gzip_types application/javascript application/json text/css image/svg+xml model/gltf-binary;
   }
   ```

网页默认写着不让搜索网站收录。想让人搜到，就删掉 `web/index.html` 和 `web/play.html` 的第 7 行，再重做一遍网页。删了以后，`npm --prefix web run check` 会说少了「不收录标记」，不用管它。

服务端可以用的环境变量：

| 名字 | 管什么 | 不写时 |
|---|---|---|
| `PORT`、`HOST` | 听哪个端口、哪个地址 | 4407、只听本机 |
| `ORIGINS` | 只收从哪些网址来的，用逗号分开 | 只收本机，和同一个主机名的网页 |
| `TRUST_PROXY` | 前面有 nginx 就写 1 | 0 |
| `HOME_CODES` | 自家的固定房间号，用逗号分开，一直都在。别写进代码，别公开 | 没有 |
| `STATIC` | 顺便发网页的夹 | 不发 |

## 想改东西，去哪个夹

| 想改什么 | 去哪 |
|---|---|
| 首页、看房、效果图这些页 | `web/src/pages/`、`web/src/viewer/` |
| 游戏：小人、走路、玩法、按钮 | `web/src/game/` |
| 一起玩的房间 | `游戏/服务端/src/`。头一回先敲 `npm --prefix 游戏/服务端 ci`，改完再敲 `node 游戏/服务端/打包.mjs` |
| 做好的模型、贴图、声音 | `web/public/` |
| 每间房多大、墙在哪 | `00-设计/生成总图.py`，出来的是 `00-设计/master_plan.json` |
| 模型怎么建的 | `blender/`，先看 [blender/说明.md](blender/说明.md) |
| 拼装、烘光、压小、出图 | `合装/`、`烘焙/`、`渲染/`，先看 [烘焙/说明.md](烘焙/说明.md) |

改网页时可以用 `npm --prefix web run dev`，存一下就看到变化。改完想查一遍，用 `npm --prefix web run check`（要 Python 3）。

想改模型：18 块模型的原件（Blender 文件）会挂在这个仓库的附件（Releases）里，下下来能直接打开改。想从头重跑建模脚本，还要原贴图和原素材（约 430 MB），那些没有放进来，要自己照 [素材来源和许可.md](素材来源和许可.md) 去下。没有它们，网页、游戏和一起玩的房间照样能跑、能改。注释里提到的 `qa/…` 是做数据、查毛病用的一次性脚本，也没有放进来；它们算好的数据都在。

## 许可

- **代码**：[MIT](LICENSE)。
- **我们自己做的模型、图、声音、文字**：[CC BY 4.0](LICENSE-ASSETS.md)，写上出处就能用，那一页有现成的一行可以抄。
- **孩子的话**：归孩子，放在这里给大家看，不在 CC BY 里。
- **别人的素材**：各按各的，逐件写在 [素材来源和许可.md](素材来源和许可.md)。比格犬、灰猫、大提琴三件是 CC BY-SA 4.0；含它们的模型包和拍到它们的图，整件也是 CC BY-SA 4.0，[这张表](LICENSE-ASSETS.md#含这三件的成品整件照-cc-by-sa-40)里列了是哪几件。

---

# Dream Castle

A child described a dream house out loud: a big fountain at the gate, a glass spiral staircase and a see-through elevator, a pool on the roof, alpacas and deer in the garden, and a small roller coaster. This is that castle, built to match, and you can walk around in it in a browser, alone or together.

**Designed by the Little Designer (a child).** The original words, transcribed and unedited, are in [00-设计/孩子原话.md](00-设计/孩子原话.md) (Chinese). AI tools helped with the modelling, drawing and coding.

## Run it

You need [Node.js](https://nodejs.org/) 22.12 or newer and about 2 GB of disk space. Blender is not needed; the finished models are in the repository.

```
git clone --depth 1 https://github.com/xiaojohn-eng/dream-castle.git
cd dream-castle
npm --prefix web ci
npm --prefix web run build
node 跑起来.mjs
```

Open <http://localhost:4407/play.html> to play, or <http://localhost:4407/> for the tour, renders and floor plans.

**Play together:** once you are in, the address ends with `#room=XXXXXX`. Open that full address in another browser or a private window (a second normal tab counts as you coming back). For phones on the same Wi-Fi, start with `node 跑起来.mjs --lan` and open the address it prints. Up to 8 people per room.

**Put it on your own server:** upload `web/dist/`, run `游戏/服务端/server.mjs` with `ORIGINS=https://example.com TRUST_PROXY=1`, and proxy `<your path>/ws` to port 4407. The nginx example above works as is. The pages ask search engines not to index them; to be found, delete line 7 of `web/index.html` and `web/play.html` and rebuild (`npm --prefix web run check` will then complain about the missing noindex tag; that is expected).

**Where things are:** `web/` site and game, `游戏/服务端/` room server, `00-设计/` design and floor plans, `blender/` modelling scripts, `合装/` `烘焙/` `渲染/` assembly, light baking and rendering. The 18 original Blender files will be attached under Releases and can be opened and edited directly. To rerun the modelling scripts from scratch you also need the source textures (about 430 MB), which are not included; download them yourself from the links in the source list.

**License:** code is [MIT](LICENSE). Our own models, images, sound and text are [CC BY 4.0](LICENSE-ASSETS.md). The child's words belong to the child and are not under CC BY. Third-party assets keep their own licenses, listed in [素材来源和许可.md](素材来源和许可.md). Three of them are CC BY-SA 4.0, and so are the model packages and pictures that contain them ([list](LICENSE-ASSETS.md)).

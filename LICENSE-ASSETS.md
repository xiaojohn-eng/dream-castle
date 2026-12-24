# 模型、图、声音、文字的许可

[LICENSE](LICENSE)（MIT）只管代码。别的东西照这一页。

## 一、我们自己做的：CC BY 4.0

城堡、花园、房间、家具、游乐场和八个小人的模型和动作；自己画的贴图、平面图、效果图、全景图；自己合成的声音和曲子；设计说明书和别的文字，都用
[知识共享 署名 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)（CC BY 4.0，全文在 [许可全文/CC-BY-4.0.txt](许可全文/CC-BY-4.0.txt)）。

可以拷、可以改、可以卖，写上出处就行。这一行可以直接抄：

> 梦想城堡，设计：小设计师（一个孩子），制作：xiaojohn-eng，https://github.com/xiaojohn-eng/dream-castle ，CC BY 4.0

英文：

> Dream Castle, designed by a child ("the Little Designer"), made by xiaojohn-eng, https://github.com/xiaojohn-eng/dream-castle , CC BY 4.0

改过的话，再加一句「有改动」。

**不包括这几样**：下面第二、三、四节说的别人的东西，和含 CC BY-SA 三件的整件；还有孩子的话。

**孩子的话归孩子。** [00-设计/孩子原话.md](00-设计/孩子原话.md) 那段话，和网页、说明书里引用的原句，放在这里是给大家看的，不在 CC BY 里。

建模、画图、写代码用了 AI 帮忙；八个小人样子的底图是画图 AI 出的。

## 二、别人做的：各按各的

城堡里还用了别人的模型、贴图、声音和字体。每一件的作者、原名、许可、链接、我们改了什么，都在 [素材来源和许可.md](素材来源和许可.md)。这些东西**不归**上面那条 CC BY 4.0 管，要照它自己的许可用。

- CC BY 4.0 的：留着原作者的名字和链接。
- CC0 和公有领域的：随便用。
- **CC BY-SA 4.0 的有三件：比格犬、灰猫、大提琴。** 我们改过（减面、缩小贴图、改色），改过的这三件也照 CC BY-SA 4.0 给出去。你再改了拿去用，也要用同一个许可（全文在 [许可全文/CC-BY-SA-4.0.txt](许可全文/CC-BY-SA-4.0.txt)）。

别人的模型上要是带着车标、钟面小字，那些标归原来的厂家，不在这里任何一条许可里。

成品模型是按房间打包的（`web/public/data/models/*.glb`），一个包里既有我们做的，也有别人做的。整包拿去用时，两边的署名都要带上：抄上面那一行，再附上 `素材来源和许可.md` 就齐了。

### 含这三件的成品，整件照 CC BY-SA 4.0

下面这些里头有比格犬、灰猫或大提琴，所以**整件都用 CC BY-SA 4.0 给出去，不是 CC BY 4.0**。里头别人的别的件，还是各按各的：

| 哪一件 | 里头有什么 |
|---|---|
| `web/public/data/models/furn_F1_MUD.*.glb`（后门厅） | 比格犬 |
| `web/public/data/models/furn_F1_PETS.*.glb`（宠物角） | 比格犬、灰猫 |
| `web/public/data/models/out_n.*.glb`（后花园） | 比格犬、灰猫 |
| `web/public/data/models/out_nw.*.glb`（小动物园） | 比格犬、灰猫 |
| `web/public/data/models/furn_F2_PIANO.*.glb`（琴房） | 大提琴 |
| `web/public/data/tex/` 里这三件自己的贴图 | 比格犬、灰猫、大提琴 |
| `web/public/media/pano/P17.*`、`web/public/media/render/C19.*`（宠物角的全景和效果图） | 灰猫、比格犬 |
| `web/public/media/pano/P36.*`（琴房的全景） | 大提琴 |
| `web/public/media/splat/S_F2_PIANO.*`（琴房的照片级漫游） | 大提琴 |

你自己截的图、录的像，要是拍到这三件，也照 CC BY-SA 4.0。

## 三、原页后来变了的九件

金海豚、大壁虎、大理石洗手台、泳池躺椅、高尔夫球车、金毛、小丑鱼、鸭子、画架，都取自公开合集 Objaverse 1.0，合集记录写的是 CC BY。后来原页改了许可，或者没了。CC BY 4.0 给出去就收不回，后来拿到那份拷贝的人也照样有这个许可（[许可原文](https://creativecommons.org/licenses/by/4.0/legalcode.en) 第 2(a)(1) 和 2(a)(5)(A) 款）。画架只在画室效果图里出现，现在的模型没用它。哪天取用、原页现在怎样，逐件写在 [素材来源和许可.md](素材来源和许可.md)；凭据在 [许可全文/凭据/当天的许可记录.json](许可全文/凭据/当天的许可记录.json)。

## 四、程序库和字体

网页里带着的程序库（three.js、Draco、Basis Universal、Spark 等）许可全文在 [web/public/licenses.txt](web/public/licenses.txt)；打包工具自动收的一份在 [web/public/许可.md](web/public/许可.md)。放到自己网站上时，这两个文件会一起带上，别删。

字体「站酷快乐体」（`web/src/game/数据/开场/kuaile.woff`，只留了用到的字）只能照 **SIL OFL 1.1** 用，版权行和全文在它旁边的 [kuaile-OFL.txt](web/src/game/数据/开场/kuaile-OFL.txt)。

`游戏/服务端/server.mjs` 里打进了 ws（MIT），版权行和许可全文写在那个文件的开头，另有一份在 [许可全文/ws-MIT.txt](许可全文/ws-MIT.txt)。

橡树、白蜡这几种树是用 EZ-Tree（MIT）长出来的，绿篱的叶子也用了它的贴图。版权行和许可全文在 [许可全文/EZ-Tree-MIT.txt](许可全文/EZ-Tree-MIT.txt)，`web/public/licenses.txt` 里也有一份。

---

**In short:** code is MIT. Our own models, images, sound and text are CC BY 4.0, except the child's own words, which belong to the child and are shown here only for reading. The font is SIL OFL 1.1. Third-party assets keep their own licenses, listed one by one in `素材来源和许可.md`. Any maker's badge or small dial lettering left on a third-party model belongs to that maker and is not covered by any license here. Three of them (Beagle, Grey Cat, Cello) are CC BY-SA 4.0. Every model package and picture that contains one of them is CC BY-SA 4.0 as a whole; the table above lists them.

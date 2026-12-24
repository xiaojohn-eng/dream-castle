// 看房页走路时用：站在哪里看得见哪些包。读法和用法都写在 看得见-核.js，这里只带上看房页的表。
// 这张表把各层的墙都当挡光的（看房页要把各层的墙都下好，才 2.5 MB），所以比游戏页那张省得多。问到以后先看 r.缺((id) => !!groups[id])：有一间该挡光的墙还没下来，就先全画
import T from './数据/看得见-看房.json'; import * as 核 from './看得见-核.js';
export class 看得见 extends 核.看得见 { constructor(文件, 边) { super(T, 文件, 边); } }
export class 看景 extends 核.看景 { constructor(w) { super(T, w); } }

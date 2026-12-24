// 游戏页用：站在哪里看得见哪些东西。读法和用法都写在 看得见-核.js，这里只带上游戏页的表。
// 游戏页的表是按「离人远的、别的楼层的房间不画，视线会从那儿穿过去」算的；看房页的墙整层都画，用另一张，见 看得见-看房.js
import T from './数据/看得见.json'; import * as 核 from './看得见-核.js';
export class 看得见 extends 核.看得见 { constructor(文件, 边) { super(T, 文件, 边); } }
export class 看景 extends 核.看景 { constructor(w) { super(T, w); } }

// 世界.js 按档取：电脑档的挡板数据
import T from './数据/挡板-电脑.json'; import { 当下判 } from './当下判.js';
export class 看景 extends 当下判 { constructor(w) { super(w, T); } }

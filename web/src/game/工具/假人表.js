// 假人：只在开发时用，正式打包不带。真的人物到齐以后，这个文件和 数据/假人/ 都可以删掉。
const F = import.meta.glob('../数据/假人/*.glb', { query: '?url', import: 'default', eager: true });
const RIG = {}; // 谁借谁的身材。现在八个人各用各的，空着
export default (n) => F[`../数据/假人/${RIG[n] || n}.glb`] || F['../数据/假人/designer.glb'];

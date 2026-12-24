// 手感数字全在这里。单位：米、秒、度。改完刷新就生效；调试时在地址后加 &debug=1，按 ` 键可以边玩边拖。
export const FEEL = {
  // 身子
  height: 1.10, radius: 0.36,
  stepUp: 0.36,        // 不用跳就能迈上去的高度
  // 跑
  runSpeed: 5.3, walkSpeed: 2.2,   // 摇杆推一点点是走
  accel: 48, brake: 58, turnBoost: 1.6, // 掉头时多给点力
  airAccel: 20, airMax: 6.4,
  waterSpeed: 3.4, wadeSpeed: 4.6,
  // 跳
  jumpHeight: 1.4, gravityUp: 24, gravityDown: 34, cutGravity: 58, // 松手早就跳得矮
  maxFall: 26, coyote: 0.11, buffer: 0.13,
  // 扑
  diveSpeed: 9.2, diveUp: 4.2, diveGroundUp: 3.4, diveSlide: 0.34, diveGetup: 0.24, diveCooldown: 0.25,
  // 滚
  rollSpeed: 8.8, rollAccel: 26, rollTurn: 0.55, rollMin: 0.35, rollMax: 4.0, rollHop: 5.2,
  // 撞
  bonkRun: 99, bonkRoll: 5.0, bonkDive: 4.2,  // 迎面撞墙快过这个数就翻一下；跑着撞墙只压扁，不翻
  bonkBack: 3.2, bonkUp: 3.4, tumbleTime: 0.48, getupTime: 0.26, // 两段加起来 0.74 秒，不到一秒
  hardFall: 15.5,      // 落地快过这个数也翻一下（约从 3.5 米以上掉下来）
  // 人撞人
  pushSoft: 9, bumpSpeed: 6.8, headBounce: 7.0,
  // 弹性
  squashSpring: 330, squashDamp: 17, landSquash: 0.045, jumpStretch: 0.26,
  leanMax: 0.34, leanRate: 12, turnRate: 16,
  // 镜头
  camDist: 5.0, camDistIn: 4.6, camOverEye: 0.12, /* 镜头看眼睛上面一点；眼睛多高从骨架读 */ camFov: 50, camFovRun: 55, camPitch: 0.35, // 小人约占屏幕高四分之一，往下看 20 度
  camMinPitch: -0.95, camMaxPitch: 1.25, camSmooth: 16, camYSmooth: 9, camOut: 3.2, camRadius: 0.2,
  camFollow: 1.15, camFollowDelay: 1.1,  // 不碰镜头 1.1 秒后，慢慢转到身后
  mouseSens: 0.0026, dragSens: 0.0050,
};
export const jumpV = (F = FEEL) => Math.sqrt(2 * F.gravityUp * F.jumpHeight) + F.gravityUp / 120; // 后一项补一步一步算少跳的那点
